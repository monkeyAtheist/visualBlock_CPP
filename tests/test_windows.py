"""Sous Windows, pour de bon (0.61) : des programmes générés par Filaire, compilés pour Windows par un MinGW-w64 croisé
(x86_64-w64-mingw32-g++) et exécutés par Wine. Les branches Windows du runtime s'exécutent enfin : les arguments relus par
GetCommandLineW, Winsock, le serveur de la face-avant, la fenêtre d'un programme à IHM lancée par CreateProcessW, le
profil du navigateur sous %LOCALAPPDATA%, un programme sans console (-mwindows) ; un programme dont l'IHM est une vue web,
écrite à la main ou dessinée, dont l'outil de Windows lit le dossier et enregistre le modèle ; et un programme dont la vue
dessinée a sa fenêtre de bureau (SDL3 et Dear ImGui), ouverte sur un écran virtuel, avec les options que seul Windows
connaît — tirée par sa barre de titre avec la vraie souris, dans un bureau virtuel de Wine. Un tableur et un arbre y sont
joués aussi : ils demandent à Windows sa virgule, le temps de son double clic, son presse-papiers.

Ce que ces essais auraient vu : la 0.59 et la 0.60 refusaient « --filaire-face » sous Windows (« argument inconnu »,
corrigé par la 0.60.1) — aucune face-avant ne s'y exécutait, et rien ici ne le montrait.

L'outil lui-même y passe aussi : filaire-console.exe, compilé comme le fait build.bat, vérifie, génère (les mêmes fichiers
que sous Linux, à l'octet près), compile et exécute un projet, et sert l'éditeur : F5, « Exécuter ce VI » depuis la
face-avant — ce que fait l'utilisateur. Son compilateur est un g++.exe de substitution (tests/wine/gxx_shim.cpp), qui
passe la main au compilateur croisé de Linux ; un projet en 32 bits en trouve un second à côté. Et le navigateur de fichiers de
l'éditeur : les emplacements que nomme le registre (le Bureau rangé dans OneDrive), les lecteurs, ce que Windows cache.

Les fils détachés (0.62) : sous Windows, les fils de MinGW-w64 (winpthreads, jusqu'à son correctif d'octobre 2026) recyclent
la fiche d'un fil que l'on détache alors qu'il a déjà fini, et le fil créé juste après peut ne jamais tourner, ou planter
le programme. Un programme à IHM laissait ainsi, parfois, une demande sans réponse : c'est ici qu'on l'a vu, une fois, puis
une fois sur trente lancements sur une machine chargée. Le banc tests/banc_fils_detaches.cpp lance deux cents fils par ce
que Filaire emploie désormais, et tous doivent tourner.

Ce qu'ils ne voient pas : Wine n'est pas Windows, ce MinGW n'est pas forcément celui de l'utilisateur, et ni Edge ni
Chrome ne sont là — la fenêtre est un faux navigateur, et celle de l'éditeur n'est pas ouverte.

Il faut les deux outils ; sans eux, ces essais sont sautés :

    apt-get install g++-mingw-w64-x86-64-posix wine64
    apt-get install xvfb openbox xdotool              # pour la fenêtre de bureau ; sans eux, son essai est sauté
    apt-get install g++-mingw-w64-i686-posix          # pour un projet en 32 bits ; sans lui, son essai est sauté
    dpkg --add-architecture i386 && apt-get update && apt-get install wine32:i386    # pour lancer aussi son programme cible
    python3 -m pytest tests/test_windows.py
"""
import http.client
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import pytest

from harness import ROOT, Server, ecrit
from test_code import code as noeud_de_code
from test_code import diagnostics
from test_core import cli, make_project, node, wire
from test_debogage import SORTIE as SORTIE_DU_BANC, Debogueur, banc as banc_du_debogage, bibliotheque as bibliotheque_a_deboguer, doubler, sans_fin
from test_debogage_transport import BANC as BANC_DEBOGAGE, LIAISON, RESOURCES, TRANSPORT as TRANSPORT_DEBOGAGE, Programme as ProgrammeDebogue
from test_dll import ESSAI as DLL_ESSAI, appels as appels_d_une_dll, projet as projet_a_dll
from test_evenements import ecoute
from test_face_avant import attend_etat, boucle, projet
from test_frame_transport import Banc, lit
from test_ihm import IHM, MESSAGE, QUESTION, SAISIE, ZONE, avec_ihm, compteur, dialogues
from test_ihm_textuelle import BANC as BANC_TEXTUEL, FERMEE as FERMEE_TEXTUELLE, OUVRE, a_la_fin, joue as joue_ici, lit as texte_de, pose_ihm
from test_methodes import FENETRE, banc as banc_des_methodes
from test_options_projet import png, regle
from test_processus import BANC as BANC_PROCESSUS, SOURCES as SOURCES_PROCESSUS, attendu as environnement_attendu
from test_projet_textuel import pose, sortie as sortie_du_programme
from test_rappels import banc as banc_des_rappels, dessin as dessin_des_rappels
from test_variables import const, show
from test_vue_apercu import a_l_adresse
from test_fenetres_ihm import programme_du_banc
from test_popups import RENDU, SUITE, TAPE, dans_la_console, joue_l_exemple, les_six, rendu, suite
from test_vue_bureau import (MACROS, OBJETS, REGULIERES, Image, bitmap_d_icone, bureau, diagramme_des_reglages, ecran,  # noqa: F401 (ecran : l'écran virtuel, pris par son nom)
                             elements_des_gestes, elements_des_rappels, elements_des_reglages, fenetre_de, fichier_ico, fichiers_generes, police_renommee, quartiers)
from test_vue_bureau_fichiers import programme_des_fichiers
from test_vue_bureau_popups import SCENARIO
from test_vue_bureau_tableur import AUTRES, CASES, FAIT, TABLEURS, VOIES, branches, choix, diagramme, lignes, saisie, titres
from test_vue_bureau_textuel import FOUR
from test_vue_dessinee import FICHIERS as FICHIERS_DESSINES
from test_vue_dessinee import MODELE as MODELE_DESSINE
from test_vue_dessinee import PAGE_DESSINEE, brut
from test_vue_tableur import ARBRE, TYPES
from test_vue_web import MODELE as MODELE_VUE
from test_vue_web import PAGE as PAGE_VUE
from test_vue_web import POINT_PNG, vue, vue_json
from test_web import valeurs as valeurs_affichees

GXX = shutil.which("x86_64-w64-mingw32-g++")
WINE = shutil.which("wine64") or ("/usr/lib/wine/wine64" if os.path.exists("/usr/lib/wine/wine64") else None)
SERVEUR = shutil.which("wineserver") or ("/usr/lib/wine/wineserver" if os.path.exists("/usr/lib/wine/wineserver") else None)

pytestmark = pytest.mark.skipif(os.name == "nt" or not GXX or not WINE, reason="il faut x86_64-w64-mingw32-g++ et wine64 (voir l'en-tête du fichier)")

OUI = {"ok": True}


@pytest.fixture(scope="module")
def prefixe(tmp_path_factory):
    """Un Windows neuf pour ces essais (le préfixe de Wine), et son serveur gardé en marche : chaque programme part plus vite."""
    # Le wineserver de Debian et d'Ubuntu range ses fichiers sous /run/user/<uid> ; sans ce dossier, il s'arrête (free():
    # invalid pointer). On le crée si on peut.
    courant = f"/run/user/{os.getuid()}"
    if not os.path.isdir(courant):
        try:
            os.makedirs(courant, mode=0o700)
        except OSError:
            pytest.skip(f"{courant} n'existe pas et ne se crée pas : ce wineserver ne démarre pas sans lui")
    d = str(tmp_path_factory.mktemp("wine"))
    env = dict(os.environ, WINEPREFIX=os.path.join(d, "prefixe"), WINEDEBUG="-all", WINEDLLOVERRIDES="mscoree,mshtml=")
    env.pop("DISPLAY", None)
    # Le serveur de Wine et les services de ce Windows (services.exe, explorer.exe…) restent en marche jusqu'à la fin des
    # essais. Ils héritent des flux de qui les fait démarrer : on les démarre donc ici, sans flux — sinon ils tiendraient
    # ouverts les tubes du premier programme lancé, dont la sortie ne finirait jamais.
    muet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if SERVEUR:
        subprocess.run([SERVEUR, "-p"], env=env, timeout=60, **muet)
    journal = os.path.join(d, "pret.txt")
    r = subprocess.run([WINE, "cmd", "/c", "echo pret > " + "Z:" + journal.replace("/", "\\")], timeout=300, env=env, **muet)
    if r.returncode != 0 or not os.path.exists(journal):
        if SERVEUR:
            subprocess.run([SERVEUR, "-k"], env=env, timeout=60, **muet)
        pytest.skip("Wine ne démarre pas ici")
    yield env
    if SERVEUR:
        subprocess.run([SERVEUR, "-k"], env=env, timeout=60, **muet)


def croise(d, compilateur=(GXX,)):
    """Compile pour Windows le programme que l'outil vient de générer dans <projet>/build/gen, comme il le ferait lui-même
    sous Windows : les sources que son CMakeLists.txt nomme, chacune en objet et avec ses options — à -O2, où g++ appelait dans
    le vide les interfaces de Windows (tests/test_fenetre.py) —, puis l'édition de liens (-static ; -mwindows pour un programme à
    IHM ; les bibliothèques de Windows qu'il demande). Rend le chemin de l'exécutable, à côté de celui de Linux. Le compilateur
    se donne avec ses options."""
    gen = os.path.join(d, "build", "gen")
    with open(os.path.join(gen, "CMakeLists.txt"), encoding="utf-8") as f:
        cmake = f.read()
    cible = re.search(r"^add_executable\((\S+)\n((?:  \S+\n)+)\)", cmake, re.M)
    assert cible, cmake
    exe, sources = cible.group(1), cible.group(2).split()
    libs = []
    for bloc in re.findall(r"^if\(WIN32\)\n((?:  .*\n)+?)(?:else\(\)|endif\(\))", cmake, re.M):
        for ligne in bloc.splitlines():
            if "target_link_libraries" in ligne:
                libs += ["-l" + lib for lib in ligne.split("PRIVATE")[1].strip(" )").split()]
    objets = os.path.join(d, "build", "win", exe)
    os.makedirs(objets, exist_ok=True)
    faits = []
    for src in sources:
        obj = os.path.join(objets, os.path.basename(src)[:-4] + ".o")
        r = subprocess.run([*compilateur, "-std=c++17", "-fwrapv", "-O2", "-Wall", "-Wextra", "-Werror", "-I", gen, "-c", os.path.join(gen, src), "-o", obj], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, (src, r.stderr[:3000])
        faits.append(obj)
    sortie = os.path.join(d, "build", "bin", exe + ".exe")
    os.makedirs(os.path.dirname(sortie), exist_ok=True)
    fenetre = ["-mwindows"] if "WIN32_EXECUTABLE ON" in cmake else []
    r = subprocess.run([*compilateur, "-static", *fenetre, "-o", sortie, *faits, *sorted(set(libs))], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:3000]
    return sortie


def sous_systeme(exe):
    """Le sous-système de l'exécutable, lu dans son en-tête : 2, une fenêtre (pas de console) ; 3, la console."""
    with open(exe, "rb") as f:
        octets = f.read(4096)
    pe = int.from_bytes(octets[0x3C:0x40], "little")
    assert octets[pe:pe + 4] == b"PE\0\0"
    return int.from_bytes(octets[pe + 24 + 68:pe + 24 + 70], "little")


def texte(octets):
    return octets.decode("utf-8").replace("\r\n", "\n")


def windows_neuf(env):
    """Arrête ce Windows ; le programme suivant le fait repartir. Son bureau (explorer.exe) garde l'écran de qui l'a fait
    démarrer tant que des programmes s'y suivent : démarré par une commande sans écran, il n'ouvrirait la fenêtre de personne
    (« Couldn't create window », selon l'ordre où les essais se jouent)."""
    if SERVEUR:
        subprocess.run([SERVEUR, "-k"], env=env, timeout=60, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def mene_la_boite(p, titre, touches, env, delai=60):
    """La boîte des fichiers qu'ouvre le programme p, menée au clavier dès qu'elle l'a : ces touches, et l'on attend qu'elle se ferme ; restée
    là, elle les reçoit encore. Rend ce que rend le programme, une fois fini."""
    def x(*args):
        return subprocess.run(["xdotool", *args], env=env, capture_output=True, text=True, timeout=30).stdout.split()

    limite = time.time() + delai
    while p.poll() is None and time.time() < limite:
        time.sleep(0.1)
        ouvertes = x("search", "--onlyvisible", "--name", f"^{titre}$")
        if not ouvertes or x("getactivewindow") != ouvertes[-1:]:
            continue
        time.sleep(0.3)                                                                       # son champ prend le clavier un instant après elle
        for touche in touches:
            x(*touche)
        ferme = time.time() + 5
        while time.time() < ferme and set(ouvertes) & set(x("search", "--onlyvisible", "--name", f"^{titre}$")):
            time.sleep(0.1)
    return p.wait(5)


def wine(env, exe, *args, cwd=None, entree=None, delai=60, **plus):
    """Exécute un programme de Windows jusqu'à sa fin : (code, sortie, erreurs). Un programme à qui on donne un écran
    (DISPLAY) part dans un Windows neuf, qui prend cet écran."""
    if "DISPLAY" in plus:
        windows_neuf(env)
    r = subprocess.run([WINE, exe, *args], cwd=cwd, input=entree.encode("utf-8") if entree is not None else None, stdin=None if entree is not None else subprocess.DEVNULL,
                       capture_output=True, timeout=delai, env={**env, **plus})
    return r.returncode, texte(r.stdout), texte(r.stderr)


class Programme:
    """Un programme de Windows qui tourne, et la page que l'essai joue auprès de lui."""

    def __init__(self, env, exe, *args, cwd=None, **plus):
        self.p = subprocess.Popen([WINE, exe, *args], cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**env, **plus})
        self.sorties, self.erreurs = [], []
        self._fils = [threading.Thread(target=self._pompe, args=(flux, ou), daemon=True) for flux, ou in ((self.p.stdout, self.sorties), (self.p.stderr, self.erreurs))]
        for f in self._fils:
            f.start()
        self.port, self.jeton, self.version, self.valeurs, self.dernier = 0, "", 0, {}, {}

    @staticmethod
    def _pompe(flux, ou):
        for ligne in flux:
            ou.append(ligne.decode("utf-8", "replace").rstrip("\r\n"))

    def adresse(self, url=None, delai=30):
        """L'adresse de la page : celle qu'on donne, ou celle que le programme écrit quand aucune fenêtre ne s'ouvre."""
        limite = time.time() + delai
        while url is None and time.time() < limite:
            for ligne in list(self.erreurs):
                if ligne.startswith("IHM : "):
                    url = ligne[len("IHM : "):]
            assert url or self.p.poll() is None, (self.p.returncode, self.erreurs)
            time.sleep(0.01)
        m = re.fullmatch(r"http://127\.0\.0\.1:(\d+)/\?t=([0-9a-f]{32})", url or "")
        assert m, (url, self.erreurs)
        self.port, self.jeton = int(m.group(1)), m.group(2)
        return self

    def brut(self, methode, chemin, corps=None, hote=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            c.request(methode, chemin, body=json.dumps(corps) if corps is not None else None, headers={"Host": hote} if hote else {})
            r = c.getresponse()
            donnees = r.read()
        except (OSError, http.client.HTTPException) as e:
            # Le programme ne répond pas (une demande d'état attend cinq secondes au plus) : dire ce qu'on sait de lui. C'est
            # arrivé une fois, à la 0.62, sans qu'on sache pourquoi ; rejoué des dizaines de fois, cela n'est pas revenu.
            en_cours = subprocess.run(["ps", "-eo", "pid,etime,stat,args"], capture_output=True, text=True).stdout
            wine = [ligne[:140] for ligne in en_cours.splitlines() if ".exe" in ligne or "wineserver" in ligne or "winedbg" in ligne]
            etat = "vivant" if self.p.poll() is None else f"fini (code {self.p.returncode})"
            raise AssertionError(("le programme ne répond pas", methode, chemin.split("?")[0], type(e).__name__, str(e), etat, self.erreurs[-10:], wine)) from e
        finally:
            c.close()
        return r.status, donnees

    def demande(self, methode, chemin, corps=None, **k):
        code, donnees = self.brut(methode, chemin + ("&" if "?" in chemin else "?") + "t=" + self.jeton, corps, **k)
        return code, json.loads(donnees.decode("utf-8"))

    def etat(self, since=None, page="p1"):
        code, st = self.demande("GET", f"/state?since={self.version if since is None else since}" + (f"&page={page}" if page else ""))
        assert code == 200, (code, st)
        self.valeurs.update(st["values"])
        self.version, self.dernier = st["version"], st
        return st

    def attend(self, condition, delai=20):
        limite = time.time() + delai
        while time.time() < limite:
            self.etat()
            if condition(self):
                return self
        raise AssertionError(("pas à temps", self.valeurs, self.dernier, self.erreurs))

    def boite(self):
        return self.attend(lambda p: "dialog" in p.dernier).dernier["dialog"]

    def sortie(self, delai=30):
        try:
            code = self.p.wait(delai)
        except subprocess.TimeoutExpired:
            self.tue()
            raise AssertionError(("le programme ne s'est pas arrêté", self.sorties, self.erreurs))
        for f in self._fils:
            f.join(5)
        return code

    def tue(self):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait(10)


@pytest.fixture
def lance(prefixe):
    lances = []

    def lanceur(exe, *args, **k):
        lances.append(Programme(prefixe, exe, *args, **k))
        return lances[-1]

    yield lanceur
    for p in lances:
        p.tue()
    # Arrêter l'explorateur n'arrête pas ce qu'il a lancé. Resté là, un programme garderait son bureau virtuel : l'explorateur de
    # l'essai suivant, qui le trouverait ouvert, lui remettrait son programme et finirait aussitôt.
    if any("explorer" in p.p.args for p in lances):
        windows_neuf(prefixe)


def genere(d, *options):
    code, out = cli("gen", d, *options)
    assert code == 0, out[-2000:]


# --- l'outil ----------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def outil(tmp_path_factory, prefixe):
    """L'outil compilé pour Windows comme le fait build.bat (filaire-console.exe), et l'environnement où il trouve son
    compilateur : un g++.exe de substitution, qui passe la main au compilateur croisé de Linux."""
    d = tmp_path_factory.mktemp("outil")
    objets = []
    sources = sorted(f for f in os.listdir(os.path.join(ROOT, "src")) if f.endswith(".cpp"))
    en_cours = []
    for src in sources:
        obj = str(d / (src[:-4] + ".o"))
        objets.append(obj)
        en_cours.append((src, subprocess.Popen([GXX, "-std=c++17", "-O0", "-c", os.path.join(ROOT, "src", src), "-o", obj], stderr=subprocess.PIPE, text=True)))
        while len(en_cours) >= (os.cpu_count() or 2):
            nom, p = en_cours.pop(0)
            assert p.wait(900) == 0, (nom, p.stderr.read()[:3000])
    for nom, p in en_cours:
        assert p.wait(900) == 0, (nom, p.stderr.read()[:3000])
    exe = str(d / "filaire-console.exe")
    r = subprocess.run([GXX, "-o", exe, *objets, "-static", "-lws2_32"], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:3000]
    # Le compilateur : g++.exe, son script, le dossier où ils se passent le code de sortie.
    gxx = d / "gxx"
    (gxx / "st").mkdir(parents=True)
    shutil.copy(os.path.join(ROOT, "tests", "wine", "run.sh"), gxx / "run.sh")
    os.chmod(gxx / "run.sh", 0o755)
    r = subprocess.run([GXX, "-static", "-O1", "-o", str(gxx / "g++.exe"), os.path.join(ROOT, "tests", "wine", "gxx_shim.cpp")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:2000]
    for nom in ("ar.exe", "windres.exe"):          # à côté du compilateur (run.sh les distingue)
        shutil.copy(gxx / "g++.exe", gxx / nom)
    env = {**prefixe, "FILAIRE_GXX": windows(str(gxx / "g++.exe")), "GXX_SHIM_DIR": str(gxx), "FILAIRE_IHM_BROWSER": "aucun"}
    return exe, env


def filaire(outil, *args, cwd=None, delai=180):
    """Une commande de l'outil sous Wine : (code, sortie et erreurs)."""
    exe, env = outil
    r = subprocess.run([WINE, exe, args[0], "--dev", windows(ROOT), *args[1:]], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=delai, env=env)
    return r.returncode, texte(r.stdout + r.stderr)


class ServeurWindows(Server):
    """L'éditeur servi par l'outil de Windows, sous Wine."""

    def __init__(self, outil, workspace):
        super().__init__(workspace=workspace)
        self.exe, self.env = outil

    def start(self):
        cmd = [WINE, self.exe, "serve", windows(self.workspace), "--port", str(self.port), "--no-browser", "--dev", windows(ROOT)]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**self.env, "FILAIRE_CONFIG": windows(self.config)})
        limite = time.time() + 60
        while time.time() < limite:
            try:
                c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
                c.request("GET", "/")
                html = c.getresponse().read().decode("utf-8")
                c.close()
                self.token = re.search(r'name="filaire-token" content="([0-9a-f]+)"', html).group(1)
                return self
            except (OSError, AttributeError, http.client.HTTPException):
                assert self.proc.poll() is None, "le serveur s'est arrêté"
                time.sleep(0.2)
        raise RuntimeError("le serveur ne répond pas")


def test_l_outil(tmp_path, outil):
    """L'outil de Windows : sa version, sa vérification d'un projet, les fichiers qu'il génère (ceux de Linux, à l'octet
    près), son compilateur, la compilation et l'exécution d'un projet, d'un VI seul avec ses options. Lancé sans console
    par un autre programme, sa sortie dans un tube : une ligne de commande comme une autre."""
    code, out = filaire(outil, "--version")
    with open(os.path.join(ROOT, "src", "util.cpp"), encoding="utf-8") as f:
        version = re.search(r'kVersion = "([^"]+)"', f.read()).group(1)
    assert (code, out) == (0, f"filaire {version}\n")
    code, out = filaire(outil, "toolchains")
    assert code == 0 and re.search(r"^gcc +g\+\+ \d+", out, re.M) and "Cible : x86_64-w64-mingw32" in out, out
    for exemple in ("Demo", "DemoGraphes", "DemoClasses", "DemoFaceAvant"):
        for cote in ("w", "l"):
            shutil.copytree(os.path.join(ROOT, "examples", exemple), tmp_path / cote / exemple)
        code, out = filaire(outil, "check", exemple, cwd=tmp_path / "w")
        assert code == 0 and "aucune erreur" in out, out
        code, out = filaire(outil, "gen", exemple, cwd=tmp_path / "w")
        assert code == 0, out
        assert cli("gen", str(tmp_path / "l" / exemple))[0] == 0
        w, l = tmp_path / "w" / exemple / "build" / "gen", tmp_path / "l" / exemple / "build" / "gen"
        assert sorted(os.listdir(w)) == sorted(os.listdir(l))
        for f in os.listdir(l):
            assert (w / f).read_bytes() == (l / f).read_bytes(), (exemple, f)
    code, out = filaire(outil, "run", "Demo", cwd=tmp_path / "w")
    assert code == 0 and out.endswith("\nMoyenne = 9.75\nen dessous du seuil\nmoyenne = 9.75\n") and "\r" not in out, out
    assert " -o bin/Demo.exe " in out and "-static" in out
    code, out = filaire(outil, "build", "Demo", cwd=tmp_path / "w")
    assert code == 0 and "Déjà compilé" in out, out
    code, out = filaire(outil, "run", "DemoGraphes", "--face", "Main", "--", "--frequence=250", cwd=tmp_path / "w")
    assert code == 0 and re.search(r"^fréquence mesurée = 249\.9\d+$", out, re.M) and "-lws2_32" in out, out[-600:]
    # Une erreur de compilation revient à l'outil, qui la rend au nœud de code, à la ligne de son texte.
    noeuds = [const("n1", "f64", 2, 40, 40), noeud_de_code("n2", 160, 40, "double k = 3;\n\ny = x * coef;\ny += k;", [("a", "x", "f64")], [("b", "y", "f64")]), show("n3", 500, 40)]
    make_project(str(tmp_path / "w"), {"Main": (noeuds, [wire(1, ("n1", "out"), ("n2", "a")), wire(2, ("n2", "b"), ("n3", "x"))])}, name="Faute")
    code_, out = filaire(outil, "build", "Faute", cwd=tmp_path / "w")
    trouvees = diagnostics(out)
    assert code_ == 1 and [ou for ou, _ in trouvees] == ["Main / n2, ligne 3"] and "coef" in trouvees[0][1] and "Échec de la compilation" in out, out[-800:]


def test_des_fichiers_libres(tmp_path, outil):
    """DemoFichiers, dont le diagramme se mêle à du C++ et à du C écrits à la main (code/), compilé en .exe et exécuté par
    l'outil de Windows ; une erreur dans un de ces fichiers lui est rendue, à sa ligne."""
    shutil.copytree(os.path.join(ROOT, "examples", "DemoFichiers"), tmp_path / "DemoFichiers")
    code, out = filaire(outil, "run", "DemoFichiers", cwd=tmp_path)
    assert code == 0 and "\nénergie = 120\nrésumé = Essai : 4 valeurs, moyenne 5\ncontrôle = 44790\n" in out, out[-1500:]
    exe = tmp_path / "DemoFichiers" / "build" / "bin" / "DemoFichiers.exe"
    assert exe.read_bytes()[:2] == b"MZ" and "-x c -c ../code/controle.c" in out
    with open(tmp_path / "DemoFichiers" / "code" / "mesures.cpp", "a", encoding="utf-8") as f:
        f.write("int fautive() { return absente; }\n")
    ligne = (tmp_path / "DemoFichiers" / "code" / "mesures.cpp").read_text(encoding="utf-8").count("\n")
    code, out = filaire(outil, "build", "DemoFichiers", cwd=tmp_path)
    assert code == 1 and f"[code/mesures.cpp, ligne {ligne}]" in out and "absente" in out, out[-1500:]


def test_un_projet_textuel(tmp_path, outil):
    """DemoTextuel, un projet sans diagramme, compilé et exécuté par l'outil de Windows : du C++ et du C dans des dossiers, un
    fichier de données, les arguments de sa ligne de commande, ses accents."""
    shutil.copytree(os.path.join(ROOT, "examples", "DemoTextuel"), tmp_path / "DemoTextuel")
    code, out = filaire(outil, "run", "DemoTextuel", "--", "code/donnees/temperatures.csv", "3", cwd=tmp_path)
    assert code == 0 and "\n24 relevés lus dans code/donnees/temperatures.csv\n\n" in out and "\n  écart type    4.2 °C\n" in out, out[-1500:]
    assert len(re.findall(r"^ +\d+\.\d à +\d+\.\d \|#+ \d+$", out, re.M)) == 3 and "\r" not in out, out[-600:]
    assert "-x c -c ../code/affichage/histogramme.c" in out and " -o bin/DemoTextuel.exe " in out and "-static" in out, out[:3000]
    assert sous_systeme(str(tmp_path / "DemoTextuel" / "build" / "bin" / "DemoTextuel.exe")) == 3       # une console
    code, out = filaire(outil, "run", "DemoTextuel", "--", "absent.csv", cwd=tmp_path)
    assert code == 1 and "Déjà compilé" in out and out.endswith("Le fichier « absent.csv » ne s'ouvre pas.\n"), out[-600:]


def test_un_projet_textuel_dans_l_editeur(tmp_path, outil):
    """Créé, compilé et exécuté par l'éditeur que sert l'outil de Windows : un programme qui pose une question, dont le texte
    arrive avant la réponse, comme ce qu'il écrit avant de planter ; ce que l'éditeur de liens de MinGW-w64 reproche, rendu à
    sa ligne ; un programme sans console (WinMain) ; une DLL et son DllMain."""
    with ServeurWindows(outil, str(tmp_path)) as srv:
        def compile_(projet, run=False, **corps):
            code, r = srv.post("/api/build", {"project": projet, "run": run, "args": [], **corps})
            assert code == 200 and "job" in r, r
            return srv.wait_job(timeout=300)

        assert srv.post("/api/project/create", {"name": "Neuf", "kind": "cpp"})[0] == 200
        fin, entrees = compile_("Neuf", run=True)
        assert fin["ok"], dit(entrees)[-6:]
        pose(str(tmp_path / "Question"), {"main.c": '#include <stdio.h>\n#include <stdlib.h>\nint main(void)\n{\n    int n = 0;\n    printf("Nombre ? ");\n'
                                                    '    if (scanf("%d", &n) != 1) return 1;\n    printf("double : %d", 2 * n);\n    _Exit(3);\n}\n'})
        assert srv.post("/api/build", {"project": "Question", "run": True, "args": []})[0] == 200
        lu, depuis, limite = "", 0, time.time() + 120
        while "Nombre ? " not in lu and time.time() < limite:
            j = srv.get(f"/api/job?since={depuis}")[1]
            lu, depuis = lu + sortie_du_programme(j["entries"]), j["next"]
            time.sleep(0.02)
        assert lu == "Nombre ? "
        assert srv.post("/api/job/input", {"text": "21\n"})[0] == 200
        fin, entrees = srv.wait_job(timeout=60)
        assert not fin["ok"] and sortie_du_programme(entrees).endswith("double : 42"), dit(entrees)[-6:]

        pose(str(tmp_path / "Liens"), {
            "main.cpp": "int fantome(int);\n\nint main()\n{\n    return fantome(1);\n}\n",
            "un/a.cpp": "\nint jumelle() { return 1; }\n", "deux/b.cpp": "\n\nint jumelle() { return 2; }\n"})
        for debogage in (False, True):
            fin, entrees = compile_("Liens", debug=debogage)
            vu = [(d["file"], d["line"], d["message"]) for d in fin["diagnostics"]]
            assert any(f == "main.cpp" and n == 5 and "fantome(int)" in m for f, n, m in vu), (vu, dit(entrees)[-12:])
            assert any(f == "un/a.cpp" and n == 2 and "multiple definition" in m for f, n, m in vu), (vu, dit(entrees)[-12:])

        pose(str(tmp_path / "Fenetre"), {"main.cpp": '#include <windows.h>\n#include <cstdio>\n\nint WINAPI WinMain(HINSTANCE, HINSTANCE, LPSTR ligne, int)\n{\n'
                                                     '    std::printf("[%s]\\n", ligne);\n    return 0;\n}\n'})
        assert srv.post("/api/check", {"project": "Fenetre"})[1]["diagnostics"] == []
        code, r = srv.post("/api/build", {"project": "Fenetre", "run": True, "args": ["deux mots", "x"]})
        assert code == 200, r
        fin, entrees = srv.wait_job(timeout=300)
        assert fin["ok"] and sortie_du_programme(entrees) == '["deux mots" x]\r\n', dit(entrees)[-6:]      # sa ligne de commande, telle quelle

        assert srv.post("/api/project/create", {"name": "Ma Mesure", "kind": "cpp", "output": "dll"})[0] == 200
        ecrit(str(tmp_path / "Ma Mesure" / "code" / "entree.cpp"), '#include <windows.h>\n\nBOOL WINAPI DllMain(HINSTANCE, DWORD, LPVOID) { return TRUE; }\n')
        fin, entrees = compile_("Ma Mesure")
        assert fin["ok"], dit(entrees)[-6:]
        bin_ = tmp_path / "Ma Mesure" / "build" / "bin"
        noms = subprocess.run(["x86_64-w64-mingw32-objdump", "-p", str(bin_ / "Ma_Mesure.dll")], capture_output=True, text=True, check=True).stdout
        assert "ma_mesure_additionner" in noms, sorted(os.listdir(bin_))
        (tmp_path / "appel.cpp").write_text('#include "ma_mesure.h"\nint main() { return ma_mesure_additionner(2, 3) == 5 ? 0 : 1; }\n')
        r = subprocess.run([GXX, "-static", "-I", str(tmp_path / "Ma Mesure" / "code"), str(tmp_path / "appel.cpp"), str(bin_ / "libMa_Mesure.dll.a"), "-o", str(bin_ / "appel.exe")],
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr[:2000]
        assert wine(outil[1], str(bin_ / "appel.exe"))[0] == 0


def test_l_ihm_d_un_projet_textuel(tmp_path, outil, lance):
    """L'IHM d'un projet textuel et son ui.h. L'outil de Windows écrit les fichiers de celui de Linux, à l'octet près, et compile un
    programme sans console ; ce que l'IHM a de commun à tous les projets est gardé pour le poste, et le second projet le reprend. Le
    banc de tests/test_ihm_textuelle.py rend sous Windows ce qu'il rend ici : ses valeurs, ses erreurs d'emploi ; ses minuteries, ses
    gestes, sa propre boucle. Puis l'exemple : son four chauffe, et « Quitter » demande."""
    exemple = os.path.join(ROOT, "examples", "DemoIHMTextuelle")
    for cote in ("w", "l"):
        shutil.copytree(exemple, tmp_path / cote / "DemoIHMTextuelle")
        os.remove(tmp_path / cote / "DemoIHMTextuelle" / "code" / "ui.h")
        pose_ihm(str(tmp_path / cote / "Banc"), BANC_TEXTUEL, {"main.c": texte_de(ROOT, "tests", "banc_ihm_textuelle.c")}, cstandard="c89", build={"warnings": "strict"})
    exes = {}
    for k, nom in enumerate(("Banc", "DemoIHMTextuelle")):
        code, out = filaire(outil, "build", nom, cwd=tmp_path / "w", delai=600)
        assert code == 0 and "warning" not in out and " -mwindows" in out, out[-3000:]
        assert (" -c gen/ui_transport.cpp " in out, "Déjà compilé" in out) == (k == 0, False), out[:3000]
        assert cli("build", str(tmp_path / "l" / nom))[0] == 0
        for ou in ("code", "build/gen"):
            w, l = tmp_path / "w" / nom / ou, tmp_path / "l" / nom / ou
            assert sorted(os.listdir(w)) == sorted(os.listdir(l)) and "ui.h" in os.listdir(tmp_path / "l" / nom / "code")
            for x in os.listdir(l):
                assert (w / x).read_bytes() == (l / x).read_bytes(), (nom, x)
        exes[nom] = str(tmp_path / "w" / nom / "build" / "bin" / (nom + ".exe"))
        assert sous_systeme(exes[nom]) == 2 and a_la_fin(exes[nom], "x86_64-w64-mingw32-objdump") == {OUVRE}
    with open(os.path.join(exemple, "code", "ui.h"), "rb") as x:
        assert (tmp_path / "w" / "DemoIHMTextuelle" / "code" / "ui.h").read_bytes() == x.read()

    # Sans fenêtre : les mêmes lignes qu'ici, sauf l'exposant qu'écrit le printf de Windows.
    for scene in ("values", "misuse"):
        code, sortie, erreurs = wine(outil[1], exes["Banc"], scene)
        assert (code, sortie.replace("1e+010", "1e+10"), erreurs.splitlines()) == joue_ici(str(tmp_path / "l" / "Banc" / "build" / "bin" / "Banc"), scene)

    def ouvre(exe, *args):
        p = lance(exe, *args, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
        assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True}) == (200, OUI)
        return p

    def regle_(p, cible, valeur, **quoi):
        assert p.demande("POST", "/set", {"id": cible, "value": valeur, **quoi})[1]["ok"] is True, (cible, valeur)

    p = ouvre(exes["Banc"], "timers")
    p.attend(lambda q: q.dernier["done"])
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 3 and p.sorties == ["timer 1", *["tick 0 12 1"] * 3, "run 3"], (p.sorties, p.erreurs)
    p = ouvre(exes["Banc"], "loop")
    regle_(p, "Speed", 33)
    p.attend(lambda q: len(q.sorties) > 1)
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 4 and p.sorties == ["open", "any 5 1 v=33/20 t=<33>/<20> i=-1 x=0,0 c=-1,-1 k=<> n=<>", FERMEE_TEXTUELLE, "closed 1 0 0 33"], (p.sorties, p.erreurs)
    p = ouvre(exes["Banc"], "run")
    regle_(p, "Name", "zoé")
    regle_(p, "Menu", "Quit")
    p.attend(lambda q: q.dernier["done"])
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 7 and [x.split(" i=")[0] for x in p.sorties] == ["any 10 1 v=0/0 t=<zoé>/<Ève>", "quit 1 1 v=1/-1 t=<Quit>/<>", "any 1 1 v=1/-1 t=<Quit>/<>", "run 7"], (p.sorties, p.erreurs)

    p = ouvre(exes["DemoIHMTextuelle"])
    p.attend(lambda q: q.valeurs.get("Setpoint") == 60)
    regle_(p, "Program", 2)
    regle_(p, "Power", True)
    p.attend(lambda q: q.valeurs["Setpoint"] == 120 and q.valeurs["Heater"] is True and q.valeurs["Temperature"] > 25)
    assert [ligne[1] for ligne in p.valeurs["Log"]] == ["Polymérisation, 120 °C", "Le four chauffe."] and p.valeurs["Log"][0][0] == "20 °C"
    regle_(p, "MainMenu", "Quit")
    b = p.boite()
    assert b["text"] == "Le four chauffe encore. Quitter quand même ?" and p.demande("POST", "/answer", {"id": b["id"], "button": 0}) == (200, OUI)
    p.attend(lambda q: q.dernier["done"])
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0 and p.sorties == [] and p.erreurs[1:] == []


def test_une_vue_web(tmp_path, outil, lance):
    """Un projet dont l'IHM est une vue web. L'outil de Windows lit le dossier de la vue — sa page, une feuille de style
    dans un sous-dossier, dont les fins de ligne restent celles du disque, une image — et génère les fichiers de celui de
    Linux, à l'octet près : les chemins de la vue y sont écrits avec « / ». Le programme qu'il compile, sans console, sert
    sa vue, filaire.js et vue.json ; il vit et finit comme un programme dont la face-avant est l'IHM. Par l'éditeur que
    sert l'outil de Windows, un projet reçoit sa vue de départ, dessinée et encore vide : le modèle de l'outil, tel quel."""
    fichiers = {"index.html": PAGE_VUE, "css/style.css": "p { color: #18222e; }\r\n", "images/point.png": POINT_PNG}
    for cote in ("w", "l"):
        vue(projet(tmp_path / cote, {"Main": boucle()}, nom="Compteur"), MODELE_VUE, fichiers)
    code, out = filaire(outil, "check", "Compteur", cwd=tmp_path / "w")
    assert code == 0 and "aucune erreur" in out, out
    code, out = filaire(outil, "gen", "Compteur", cwd=tmp_path / "w")
    assert code == 0, out
    assert cli("gen", str(tmp_path / "l" / "Compteur"))[0] == 0
    w, l = tmp_path / "w" / "Compteur" / "build" / "gen", tmp_path / "l" / "Compteur" / "build" / "gen"
    assert sorted(os.listdir(w)) == sorted(os.listdir(l)) and "fl_ihm_page.cpp" in os.listdir(l)
    for f in os.listdir(l):
        assert (w / f).read_bytes() == (l / f).read_bytes(), f
    assert '{"css/style.css", "text/css; charset=utf-8", ' in (w / "fl_ihm_page.cpp").read_text(encoding="utf-8")
    code, out = filaire(outil, "build", "Compteur", cwd=tmp_path / "w")
    assert code == 0 and " -mwindows" in out and "-o bin/Compteur.exe" in out, out[-1500:]
    exe = str(tmp_path / "w" / "Compteur" / "build" / "bin" / "Compteur.exe")
    assert sous_systeme(exe) == 2
    p = lance(exe, "--gain=3", cwd=tmp_path / "w" / "Compteur", FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.brut("GET", "/") == (200, PAGE_VUE.encode("utf-8"))
    assert p.brut("GET", "/css/style.css") == (200, b"p { color: #18222e; }\r\n") and p.brut("GET", "/images/point.png") == (200, POINT_PNG)
    with open(os.path.join(ROOT, "web", "js", "filaire.js"), "rb") as f:
        assert p.brut("GET", "/filaire.js") == (200, f.read())
    modele = json.loads(p.brut("GET", "/vue.json")[1].decode("utf-8"))
    assert (modele["title"], modele["stop"], [v["id"] for v in modele["variables"]]) == ("Compteur web", "arreter", ["gain", "arreter", "pas", "total", "produit", "tours", "seuil", "memo"])
    assert p.brut("GET", "/panel.json")[0] == 404 and p.brut("GET", "/vue.ihm.json")[0] == 404 and p.brut("GET", "/css\\style.css")[0] == 404
    assert p.demande("POST", "/hello", {"page": "p1", "traced": {"tours": 8}, "dialogs": True}) == (200, OUI)
    p.attend(lambda q: q.valeurs.get("tours", 0) >= 3 and "seuil" in q.valeurs)
    assert p.valeurs["gain"] == 3 and p.valeurs["seuil"] == 1000000
    assert p.demande("POST", "/set", {"id": "gain", "value": 10})[1]["ok"] is True
    assert p.demande("POST", "/set", {"id": "seuil", "value": 2000000})[1]["ok"] is True               # une variable locale, liée en commande
    assert p.demande("POST", "/set", {"id": "memo", "value": 1})[1]["ok"] is False                    # un indicateur
    p.attend(lambda q: q.valeurs.get("gain") == 10 and q.valeurs.get("seuil") == 2000000 and q.valeurs.get("produit", 0) >= 100)
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0
    tours = int(p.sorties[1].split(" = ")[1])
    assert p.sorties == [p.sorties[0], f"tours = {tours}", f"total = {100 + tours}"] and tours >= 3
    # L'éditeur : « IHM », choisie pour un projet qui n'en a pas.
    neuf = projet(tmp_path / "w", {"Main": boucle()}, nom="Neuf")
    with ServeurWindows(outil, str(tmp_path / "w")) as srv:
        assert srv.post("/api/project/ihm", {"project": "Neuf", "kind": "web"}) == (200, {"ok": True, "rewritten": False, "created": "ihm/principale"})
        with open(os.path.join(ROOT, "resources", "vue", "vue.ihm.json"), "rb") as attendu, open(os.path.join(neuf, "ihm", "principale", "vue.ihm.json"), "rb") as ecrit:
            assert ecrit.read() == attendu.read()
        assert os.listdir(os.path.join(neuf, "ihm", "principale")) == ["vue.ihm.json"]
        with open(os.path.join(neuf, "project.json"), "rb") as f:
            manifeste = f.read()
        assert b"\r" not in manifeste and json.loads(manifeste)["ihm"] == {"kind": "web", "view": "principale"}
        etat = next(x for x in srv.get("/api/state")[1]["projects"] if x["name"] == "Neuf")
        assert (etat["ihm"], etat["view"]) == ("web", "principale")
        assert srv.post("/api/project/ihm", {"project": "Neuf", "kind": "panel"}) == (200, {"ok": True, "rewritten": True})
        with open(os.path.join(neuf, "Main.vi.json"), "rb") as f:
            vi = f.read()
        assert b"\r" not in vi and json.loads(vi)["panel"]["ihm"]["on"] is True and os.path.exists(os.path.join(neuf, "ihm", "principale", "vue.ihm.json"))
    code, out = filaire(outil, "check", "Neuf", cwd=tmp_path / "w")
    assert code == 0 and "aucune erreur" in out, out


def test_une_vue_dessinee(tmp_path, outil, lance):
    """Une vue dessinée, sous Windows. L'outil de Windows lit le modèle de la vue et les fichiers de son dossier, et génère
    les fichiers de celui de Linux, à l'octet près. Le programme qu'il compile sert la page qui dessine la vue et ses
    modules, sous « filaire/ » — une barre oblique inverse n'y mène pas —, la feuille de style et le script de
    l'utilisateur, l'image, et vue.json avec ses éléments ; il vit et finit comme tout programme à IHM. Par l'éditeur que
    sert l'outil de Windows : le modèle s'enregistre comme sous Linux, à l'octet près, sans retour chariot ; l'aperçu de la
    vue ouvre ses adresses — 127.0.0.2 d'abord, 127.0.0.3 pour le suivant — et y sert ce que sert l'outil de Linux ; la
    page de départ d'une vue écrite à la main est celle de l'outil, telle quelle ; une image arrive dans le dossier avec
    ses octets, et en revient."""
    for cote in ("w", "l"):
        vue(projet(tmp_path / cote, {"Main": boucle()}, nom="Compteur"), MODELE_DESSINE, FICHIERS_DESSINES)
    code, out = filaire(outil, "check", "Compteur", cwd=tmp_path / "w")
    assert code == 0 and "aucune erreur" in out, out
    code, out = filaire(outil, "gen", "Compteur", cwd=tmp_path / "w")
    assert code == 0, out
    assert cli("gen", str(tmp_path / "l" / "Compteur"))[0] == 0
    w, l = tmp_path / "w" / "Compteur" / "build" / "gen", tmp_path / "l" / "Compteur" / "build" / "gen"
    assert sorted(os.listdir(w)) == sorted(os.listdir(l)) and "fl_ihm_page.cpp" in os.listdir(l)
    for f in os.listdir(l):
        assert (w / f).read_bytes() == (l / f).read_bytes(), f
    assert '{"filaire/js/vue.js", "text/javascript; charset=utf-8", ' in (w / "fl_ihm_page.cpp").read_text(encoding="utf-8")
    code, out = filaire(outil, "build", "Compteur", cwd=tmp_path / "w")
    assert code == 0 and " -mwindows" in out and "-o bin/Compteur.exe" in out, out[-1500:]
    exe = str(tmp_path / "w" / "Compteur" / "build" / "bin" / "Compteur.exe")
    p = lance(exe, "--gain=3", cwd=tmp_path / "w" / "Compteur", FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    for adresse, source, _ in PAGE_DESSINEE:
        with open(os.path.join(ROOT, source), "rb") as f:
            assert p.brut("GET", "/" if adresse == "index.html" else "/" + adresse) == (200, f.read()), adresse
    assert p.brut("GET", "/perso.css") == (200, FICHIERS_DESSINES["perso.css"].encode("utf-8")) and p.brut("GET", "/logo.png") == (200, POINT_PNG)
    modele = json.loads(p.brut("GET", "/vue.json")[1].decode("utf-8"))
    assert (modele["title"], modele["drawn"], modele["fit"], [e["id"] for e in modele["items"]]) == ("Compteur dessiné", True, "scale", [e["id"] for e in MODELE_DESSINE["items"]])
    assert p.brut("GET", "/filaire\\js\\vue.js")[0] == 404 and p.brut("GET", "/vue.ihm.json")[0] == 404 and p.brut("GET", "/filaire/js/designer.js")[0] == 404
    assert p.demande("POST", "/hello", {"page": "p1", "traced": {"memo": 8}, "dialogs": True}) == (200, OUI)
    p.attend(lambda q: q.valeurs.get("tours", 0) >= 3 and "seuil" in q.valeurs)
    assert p.demande("POST", "/set", {"id": "gain", "value": 10})[1]["ok"] is True
    assert p.demande("POST", "/set", {"id": "seuil", "value": 2000000})[1]["ok"] is True               # la variable locale qu'un élément règle
    p.attend(lambda q: q.valeurs.get("gain") == 10 and q.valeurs.get("seuil") == 2000000)
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0
    # L'éditeur : le modèle enregistré, la page de départ, une image.
    dossier = {cote: os.path.join(str(tmp_path / cote), "Compteur", "ihm", "principale") for cote in ("w", "l")}
    nouveau = {"window": {"title": "Banc d'été", "w": 500, "h": 300, "fit": "scale"},
               "items": MODELE_DESSINE["items"] + [{"id": "note", "kind": "html", "x": 10, "y": 10, "html": "<p>Écrit\nsur deux lignes</p>"}]}
    with ServeurWindows(outil, str(tmp_path / "w")) as srv, Server(workspace=str(tmp_path / "l")) as linux:
        lus = {}
        for cote, serveur in (("w", srv), ("l", linux)):
            code, lue = serveur.get("/api/view?project=Compteur")
            assert code == 200 and [f["path"] for f in lue["files"]] == ["logo.png", "perso.css", "perso.js"], lue
            code, res = serveur.post("/api/view/save", {"project": "Compteur", "model": nouveau, "digest": lue["digest"]})
            assert code == 200 and res["ok"] is True, res
            lus[cote] = (lue["model"], lue["digest"], res["digest"])
        assert lus["w"] == lus["l"]
        with open(os.path.join(dossier["w"], "vue.ihm.json"), "rb") as f, open(os.path.join(dossier["l"], "vue.ihm.json"), "rb") as g:
            ecrit = f.read()
            assert ecrit == g.read() and b"\r" not in ecrit and "Banc d'été".encode("utf-8") in ecrit
        code, refus = srv.post("/api/view/save", {"project": "Compteur", "model": nouveau, "digest": lus["w"][1]})
        assert code == 409 and "a changé sur le disque" in refus["error"], refus
        # L'aperçu : d'autres adresses de la boucle locale, ouvertes par l'outil de Windows ; ses fichiers sont ceux de
        # l'outil de Linux. Le suivant est à l'adresse d'après, et la première ne sert plus rien.
        vus = {}
        for cote, serveur in (("w", srv), ("l", linux)):
            code, avant = serveur.post("/api/view/preview", {"project": "Compteur", "overrides": {}})
            assert code == 200 and avant["ok"] is True and a_l_adresse(avant["origin"] + "/vue.json")[0] == 200, avant
            port = int(avant["origin"].rsplit(":", 1)[1])
            code, res = serveur.post("/api/view/preview", {"project": "Compteur", "overrides": {}})
            assert code == 200 and res["ok"] is True and res["errors"] == [], res
            assert serveur.port < port <= serveur.port + 21 and (avant["origin"], res["origin"]) == (f"http://127.0.0.2:{port}", f"http://127.0.0.3:{port}")
            assert a_l_adresse(res["url"])[0] == 200 and a_l_adresse(avant["origin"] + "/vue.json")[0] == 404
            pont = a_l_adresse(res["origin"] + "/filaire.js")[2].decode("utf-8")
            assert f"'{res['key']}'" in pont and f"'{serveur.url}'" in pont and "__APERCU" not in pont
            vus[cote] = (res["vue"], [a_l_adresse(f"{res['origin']}/{a}") for a in ("", "vue.json", "perso.css", "logo.png", "filaire/js/vue.js", "filaire/vue.css")])
            assert a_l_adresse(res["origin"] + "/vue.ihm.json")[0] == 404 and a_l_adresse(res["origin"] + "/filaire\\js\\vue.js")[0] == 404
        assert vus["w"] == vus["l"] and vus["w"][0]["title"] == "Banc d'été" and [v[0] for v in vus["w"][1]] == [200] * 6
        assert srv.post("/api/view/page", {"project": "Compteur"}) == (200, {"ok": True, "created": True})
        with open(os.path.join(ROOT, "resources", "vue", "index.html"), "rb") as attendu, open(os.path.join(dossier["w"], "index.html"), "rb") as f:
            assert f.read() == attendu.read()
        image = POINT_PNG + b"\r\n\x1a\n"                                                             # ce qu'une écriture en mode texte abîmerait
        code, _, corps = brut(srv, "POST", "/api/view/file?project=Compteur&name=images/point.png", image)
        assert code == 200 and json.loads(corps) == {"ok": True, "name": "images/point.png"}, corps
        with open(os.path.join(dossier["w"], "images", "point.png"), "rb") as f:
            assert f.read() == image
        assert brut(srv, "GET", "/api/view/file?project=Compteur&name=images/point.png") == (200, "image/png", image)
        assert [f["path"] for f in srv.get("/api/view?project=Compteur")[1]["files"]] == ["images/point.png", "index.html", "logo.png", "perso.css", "perso.js"]
        for nom in ("..%5Cx.png", "images%5Cautre.png", "images%5C..%5C..%5Cx.png", "C:%5Cx.png"):       # une barre oblique inverse n'est pas un chemin de la vue
            assert brut(srv, "POST", "/api/view/file?project=Compteur&name=" + nom, image)[0] == 400, nom
            assert brut(srv, "GET", "/api/view/file?project=Compteur&name=" + nom)[0] == 404, nom
        assert not os.path.exists(os.path.join(str(tmp_path / "w"), "Compteur", "x.png")) and os.listdir(os.path.join(dossier["w"], "images")) == ["point.png"]
    code, out = filaire(outil, "check", "Compteur", cwd=tmp_path / "w")
    assert code == 0, out


a_l_ecran = pytest.mark.skipif(not all(shutil.which(x) for x in ("xvfb-run", "openbox", "xdotool")),
                               reason="il faut xvfb-run, openbox et xdotool : la fenêtre du programme s'ouvre sur un écran virtuel")
# Ce que Windows dit d'une fenêtre (winuser.h) : son cadre qu'on tire, sa case d'agrandissement ; toujours au premier plan.
WS_THICKFRAME, WS_MAXIMIZEBOX, WS_CAPTION, WS_EX_TOPMOST = 0x00040000, 0x00010000, 0x00C00000, 0x00000008


def releve(dossier, nom, programme=None, delai=40):
    """Ce que le scénario d'une fenêtre de bureau a écrit par « etat:<nom>.json », dès qu'il l'a écrit."""
    chemin, limite = os.path.join(str(dossier), nom + ".json"), time.time() + delai
    while not os.path.exists(chemin):
        assert time.time() < limite and (programme is None or programme.poll() is None), f"le scénario n'a pas écrit « {nom} »"
        time.sleep(0.03)
    time.sleep(0.05)   # le fichier est écrit d'un trait, puis fermé
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


@a_l_ecran
def test_une_fenetre_de_bureau(tmp_path, outil, ecran):
    """Une vue dessinée dans une fenêtre de bureau (après la 0.62), sous Windows. L'outil de Windows génère les fichiers
    de celui de Linux, à l'octet près ; MinGW relit le runtime de la fenêtre sans un avertissement. L'outil compile Dear
    ImGui et ce runtime dans le cache du poste (%LOCALAPPDATA%\\Filaire\\Tiers, un dossier par compilateur), une fois —
    un second projet ne les recompile pas —, lie la SDL3 que Filaire livre pour MinGW-w64 et pose la notice des licences
    à côté de l'exécutable. Le programme n'a pas de console et ne demande que des DLL de Windows.

    Lancé par Wine sur un écran virtuel : sa fenêtre s'ouvre à la taille de la vue, avec son icône ; un clic règle une
    commande, la commande d'arrêt finit le diagramme, ses sorties sont écrites. Les options de la fenêtre, lues dans ce
    que Windows en dit : la taille fixe (ni cadre à tirer, ni case d'agrandissement), le premier plan, la croix grisée
    tant que le diagramme tourne puis rendue, « Déplacer » retiré du menu de la fenêtre. Et ce qu'on y fait est un
    événement pour les structures d'événements du diagramme, comme sous Linux ; un réglage que le diagramme écrit par un
    nœud « Propriétés » s'y voit ; un geste y appelle le VI de rappel de sa commande.

    Les polices : un élément qui nomme la sienne (« font ») la reçoit des dossiers de polices de Windows — celui du
    système, %WINDIR%\\Fonts, et celui que l'utilisateur garnit, %LOCALAPPDATA%\\Microsoft\\Windows\\Fonts — et du dossier
    que FILAIRE_BUREAU_POLICES ajoute, au nom accentué quand le poste des essais sait le dire à Wine. Et une police qui n'est
    dans aucun, que Windows montre pourtant aux programmes — sous Windows 11, Cascadia Mono, que le Terminal garde chez lui ;
    ici, une de celles de la machine, que Wine montre aux siens — est trouvée par DirectWrite. De même celle des nombres, dans
    l'ordre de la page : Cascadia Mono, Cascadia Code, puis Consolas.

    Avec la vraie souris, dans un bureau virtuel de Wine — la barre de titre y est celle de Windows : tirer la barre de
    titre déplace une fenêtre ordinaire, et sa croix ferme le programme ; une fenêtre qui ne se déplace pas (« movable » :
    false) reste où elle est, et sa croix inactive (« closable » : false) ne ferme rien tant que le diagramme tourne."""
    _, env = outil
    icone = fichier_ico((16, 32, bitmap_d_icone(16, quartiers(16))), (32, 32, bitmap_d_icone(32, quartiers(32))))
    for cote in ("w", "l"):
        vue(projet(tmp_path / cote, {"Main": boucle()}, nom="Bureau"), bureau(MODELE_DESSINE), {**FICHIERS_DESSINES, "favicon.ico": icone})
    vue(projet(tmp_path / "w", {"Main": boucle()}, nom="Second"), bureau(MODELE_DESSINE), FICHIERS_DESSINES)
    code, out = filaire(outil, "gen", "Bureau", cwd=tmp_path / "w")
    assert code == 0, out
    assert cli("gen", str(tmp_path / "l" / "Bureau"))[0] == 0
    w, l = tmp_path / "w" / "Bureau" / "build" / "gen", tmp_path / "l" / "Bureau" / "build" / "gen"
    assert sorted(os.listdir(w)) == sorted(os.listdir(l)) == fichiers_generes(str(tmp_path / "l" / "Bureau")) and "desktop_transport.cpp" in os.listdir(l)
    for f in os.listdir(l):
        assert (w / f).read_bytes() == (l / f).read_bytes(), f
    # La branche Windows du runtime de la fenêtre, relue par MinGW avec tous les avertissements : aucun.
    tiers = [x for sous in (("imgui",), ("imgui", "backends"), ("sdl3", "include")) for x in ("-isystem", os.path.join(ROOT, "tiers", *sous))]
    for source in ("desktop_transport.cpp", "main.cpp"):
        r = subprocess.run([GXX, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror", *MACROS.split(), "-I", str(l), *tiers, "-c", str(l / source), "-o", os.devnull],
                           capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, (source, r.stderr[:3000])

    # La compilation : le cache du poste, sous %LOCALAPPDATA% ; la SDL3 livrée ; pas de console. Un autre essai a pu y garder ce que
    # l'IHM d'un projet textuel a de commun, avec ses options à elle : dans un autre dossier.
    code, out = filaire(outil, "build", "Bureau", cwd=tmp_path / "w", delai=1200)
    assert code == 0, out[-3000:]
    cache = [os.path.join(racine, "Filaire", "Tiers") for racine, _, _ in os.walk(os.path.join(env["WINEPREFIX"], "drive_c", "users")) if racine.endswith(os.path.join("AppData", "Local"))]
    cache = [c for c in cache if os.path.isdir(c)]
    lignes = out.splitlines()
    gardes = [m.group(1) for x in lignes if (m := re.search(r"imgui\.cpp -o C:/users/\S+/AppData/Local/Filaire/Tiers/(gcc-mingw-x86_64-[0-9a-f]{16})/", x))]
    assert len(cache) == 1 and len(gardes) == 1 and gardes[0] in os.listdir(cache[0]), (cache, out[-3000:])
    objets = os.path.join(cache[0], gardes[0])
    assert sorted(f for f in os.listdir(objets) if f.endswith(".o")) == OBJETS
    lien = [x for x in lignes if "-o bin/Bureau.exe" in x]
    assert len(lien) == 1 and "/tiers/sdl3/mingw-x86_64/libSDL3.a -static -mwindows -lkernel32 -luser32 -lgdi32 " in lien[0] and "/desktop_transport.o " in lien[0], lien
    dates = {f: os.stat(os.path.join(objets, f)).st_mtime_ns for f in os.listdir(objets)}
    code, out = filaire(outil, "build", "Second", cwd=tmp_path / "w", delai=600)
    assert code == 0 and "imgui" not in "".join(x for x in out.splitlines() if " -c " in x) and "desktop_transport.cpp" not in out, out[-3000:]
    assert dates == {f: os.stat(os.path.join(objets, f)).st_mtime_ns for f in os.listdir(objets)}
    bin_ = tmp_path / "w" / "Bureau" / "build" / "bin"
    exe = str(bin_ / "Bureau.exe")
    assert sorted(os.listdir(bin_)) == ["Bureau.exe", "Bureau.licences.txt"] and sous_systeme(exe) == 2
    with open(os.path.join(ROOT, "tiers", "NOTICE.txt"), "rb") as f:
        assert (bin_ / "Bureau.licences.txt").read_bytes() == f.read()
    demandees = subprocess.run([GXX.replace("g++", "objdump"), "-p", exe], capture_output=True, text=True, check=True, timeout=120).stdout
    dll = sorted({x.split(":", 1)[1].strip().lower() for x in demandees.splitlines() if "DLL Name:" in x})
    assert dll and set(dll) <= {"advapi32.dll", "gdi32.dll", "imm32.dll", "kernel32.dll", "msvcrt.dll", "ole32.dll", "oleaut32.dll", "setupapi.dll", "shell32.dll", "user32.dll", "version.dll", "winmm.dll"}, dll

    # Le programme, sur l'écran virtuel. Un scénario joue ses gestes (FILAIRE_BUREAU_SCRIPT, tests/test_vue_bureau.py).
    decrite = vue_json(str(tmp_path / "l" / "Bureau"))

    def joue(nom, scenario, programme=exe, args=("--gain=3",), milieu=None, **reglages):
        dossier = tmp_path / nom
        dossier.mkdir()
        (dossier / "scenario.txt").write_text(scenario, encoding="utf-8")
        plus = {**ecran, "FILAIRE_BUREAU_SCRIPT": "@scenario.txt", "FILAIRE_BUREAU_TRACE": "1", **(milieu or {})}
        if reglages:
            (dossier / "vue.json").write_text(json.dumps(dict(decrite, **reglages), ensure_ascii=False), encoding="utf-8")
            plus["FILAIRE_BUREAU_VUE"] = "vue.json"
        code, sortie, erreurs = wine(env, programme, *args, cwd=dossier, delai=120, **plus)
        return code, sortie, [x.split(" s  ", 1)[1] for x in erreurs.splitlines() if x.startswith("IHM : ") and " s  " in x], erreurs, dossier

    code, sortie, reglages, erreurs, dossier = joue("ordinaire", "voir:gain=3\nvoir:produit~6\nattendre:200\netat:a.json\nclic:arret\nvoir:#fin=1\nattendre:200\netat:fin.json\nfermer")
    tours = int(re.search(r"^tours = (\d+)$", sortie, re.M).group(1))
    assert code == 0 and reglages == ["arrêter = true (armé)"] and f"produit = {3 * (tours - 1)}\n" in sortie.replace("\r", "") and "scénario" not in erreurs, (sortie, erreurs)
    a, fin = releve(dossier, "a"), releve(dossier, "fin")
    assert (a["title"], a["ended"], a["scale"], a["window"]["w"], a["window"]["h"], a["window"]["icon"]) == ("Compteur dessiné", False, 1, 500, 380, [32, 32])
    assert (fin["ended"], fin["status"], fin["said"]["tours"]) == (True, "Programme terminé", str(tours))
    style, win32 = a["window"]["win32"]["style"], a["window"]["win32"]
    assert style & WS_CAPTION == WS_CAPTION and style & WS_THICKFRAME and style & WS_MAXIMIZEBOX and not win32["exstyle"] & WS_EX_TOPMOST
    assert (win32["closeGreyed"], win32["moveInMenu"], a["window"]["resizable"], a["window"]["top"]) == (False, True, True, False)

    # Les options : taille fixe, premier plan, croix inactive, fenêtre qui ne se déplace pas. Les messages par lesquels
    # Windows commence un déplacement (son menu, un appui sur sa barre de titre) n'arrivent pas : rien n'attend, rien ne bouge.
    code, sortie, reglages, erreurs, dossier = joue("reglee", "voir:gain=3\nattendre:200\netat:a.json\nsysteme:deplacer\nsysteme:titre\nattendre:200\netat:b.json\nfermer\nattendre:300\n"
                                                   "voir:#fin=0\nclic:arret\nvoir:#fin=1\nattendre:200\netat:fin.json\nfermer", resizable=False, top=True, closable=False, movable=False)
    assert code == 0 and reglages == ["arrêter = true (armé)"] and re.search(r"^tours = \d+", sortie, re.M) and "scénario" not in erreurs, (sortie, erreurs)
    a, b, fin = releve(dossier, "a"), releve(dossier, "b"), releve(dossier, "fin")
    style, win32 = a["window"]["win32"]["style"], a["window"]["win32"]
    assert style & WS_CAPTION == WS_CAPTION and not style & WS_THICKFRAME and not style & WS_MAXIMIZEBOX and win32["exstyle"] & WS_EX_TOPMOST
    assert (win32["closeGreyed"], win32["moveInMenu"], a["window"]["resizable"], a["window"]["top"]) == (True, False, False, True)
    assert (b["window"]["x"], b["window"]["y"], b["ended"]) == (a["window"]["x"], a["window"]["y"], False)
    assert (fin["ended"], fin["window"]["win32"]["closeGreyed"], fin["window"]["win32"]["moveInMenu"]) == (True, False, False)

    # La fenêtre passe sur un écran d'une autre échelle (tests/test_vue_bureau.py) : le pilote lui envoie les deux messages que
    # Windows lui enverrait. Wine, qui ne connaît qu'une échelle, ne les envoie pas ; et le cadre qu'il dessine n'en change pas :
    # la taille n'est juste qu'à ce cadre près. Une fenêtre de taille fixe l'a au pixel près ; agrandie, elle le reste.
    for nom, marge, options in (("echelle", 12, {}), ("echelle_fixe", 0, {"resizable": False, "movable": False})):
        code, sortie, _, erreurs, dossier = joue(nom, "voir:gain=3\nattendre:200\netat:a.json\necran:1.25\nattendre:200\netat:b.json\necran:1\nattendre:200\netat:c.json\nfermer", **options)
        assert code == 0 and "scénario" not in erreurs, (sortie, erreurs)
        a, b, c = (releve(dossier, x) for x in "abc")
        assert [(e["window"]["w"], e["window"]["h"], e["screenScale"], e["scale"]) for e in (a, c)] == [(500, 380, 1, 1)] * 2, (nom, a["window"], c["window"])
        assert (b["window"]["w"], b["window"]["h"]) == pytest.approx((625, 475), abs=marge) and b["screenScale"] == 1.25 and b["scale"] == pytest.approx(1.25, abs=0.03), (nom, b["window"])
    code, sortie, _, erreurs, dossier = joue("echelle_agrandie", "voir:gain=3\nattendre:200\netat:a.json\necran:1.5\nattendre:200\netat:b.json\nfermer", start="maximized")
    a, b = releve(dossier, "a"), releve(dossier, "b")
    assert code == 0 and a["window"]["maximized"] is True and b["window"] == a["window"] and (a["screenScale"], b["screenScale"]) == (1, 1.5), (a["window"], b["window"])
    # Rendue ensuite à sa taille : celle qu'elle avait sur l'autre écran, à l'échelle de celui-ci.
    code, sortie, _, erreurs, dossier = joue("echelle_rendue", "voir:gain=3\nattendre:200\nagrandir\nattendre:300\necran:1.25\nattendre:200\netat:a.json\nrendre\nattendre:900\netat:b.json\nfermer")
    a, b = releve(dossier, "a"), releve(dossier, "b")
    assert code == 0 and "scénario" not in erreurs and (a["window"]["maximized"], b["window"]["maximized"]) == (True, False), (a["window"], b["window"], erreurs)
    assert (b["window"]["w"], b["window"]["h"]) == pytest.approx((625, 475), abs=12) and b["screenScale"] == 1.25, b["window"]

    # Une autre vue pour le même programme : un panneau, des onglets, une barre de menus (tests/test_vue_bureau.py en joue le
    # reste). L'intérieur du panneau, un onglet changé d'un clic, un menu déroulé dont un article mène à l'autre écran.
    de = {e["id"]: e for e in decrite["items"]}
    conteneurs = [{"id": "menus", "kind": "menu", "x": 0, "y": 0, "w": 500, "h": 30, "menus": [{"id": "aller", "title": "Aller", "items": [{"id": "suite", "title": "Suite", "to": "deux"}]}]},
                  {"id": "boite", "kind": "panel", "screen": "un", "x": 10, "y": 40, "w": 230, "h": 120, "text": "Réglages"}, dict(de["gain"], **{"in": "boite"}, x=10, y=10),
                  {"id": "classeur", "kind": "tabs", "screen": "un", "x": 250, "y": 40, "w": 240, "h": 120, "pages": [{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}]},
                  dict(de["produit"], **{"in": "classeur", "page": "deux"}, x=10, y=10), dict(de["arret"], x=20, y=180)]
    code, sortie, reglages, erreurs, dossier = joue("conteneurs", "voir:gain=3\nattendre:200\netat:a.json\nclic:classeur/deux\nvoir:produit~6\nclic:menus/aller\nattendre:150\netat:deroule.json\n"
                                                   "touche:Bas\ntouche:Entrée\nvoir:#ecran=deux\netat:b.json\nclic:arret\nvoir:#fin=1\nfermer",
                                                   items=conteneurs, screens=[{"id": "un", "title": "Un"}, {"id": "deux", "title": "Deux"}])
    assert code == 0 and reglages == ["arrêter = true (armé)"] and "scénario" not in erreurs, (sortie, erreurs)
    a, deroule, b = releve(dossier, "a"), releve(dossier, "deroule"), releve(dossier, "b")
    assert (a["items"]["boite"]["hold"], a["items"]["gain"]["rect"][:2], a["items"]["classeur"]["hold"]) == ([11, 69, 228, 90], [21, 79], [251, 71, 238, 88]) and "produit" not in a["items"]
    assert deroule["menu"] == {"title": "menus/aller", "list": [0, 29, 160, 67]} and "produit" in deroule["items"]
    assert (b["screen"], b["menu"], sorted(b["items"])) == ("deux", None, ["arret", "menus"])

    # Ce qu'on fait dans la fenêtre arrive aux structures d'événements du diagramme (tests/test_vue_bureau.py,
    # test_les_gestes_sont_des_evenements_pour_le_diagramme : le même projet) : un bouton armé, qui retombe après son
    # cadre ; un nombre saisi, avec sa valeur d'avant ; la fenêtre fermée, qui presse la commande d'arrêt.
    vue(projet(tmp_path / "w", {"Main": ecoute()}, nom="Gestes"), {"format": 2, "window": {"title": "Gestes", "w": 420, "h": 260, "kind": "desktop", "stop": "stop"}, "items": elements_des_gestes()}, {})
    code, out = filaire(outil, "build", "Gestes", cwd=tmp_path / "w", delai=600)
    assert code == 0 and "desktop_transport.cpp" not in out, out[-3000:]
    code, sortie, reglages, erreurs, _ = joue("gestes", "voir:fin=pas finie\nattendre:700\nclic:marche\nvoir:dernier=marche\nvoir:etat=vrai\nvoir:temoin=faux\nclic:consigne\ntaper:2.5\ntouche:Entrée\n"
                                              "voir:vu=2.5\nvoir:avant=1.5\nfermer", programme=str(tmp_path / "w" / "Gestes" / "build" / "bin" / "Gestes.exe"), args=())
    assert code == 0 and reglages == ["marche = true (armé)", "consigne = 2.5", "stop = true"] and "scénario" not in erreurs, (sortie, erreurs)
    assert all(x + "\n" in sortie.replace("\r", "") for x in ("dernier = marche", "vu = 2.5", "avant = 1.5", "fin = stop")), sortie

    # Un réglage que le diagramme écrit (tests/test_vue_bureau.py, test_un_reglage_que_le_diagramme_ecrit : le même projet) :
    # par leur variable, le cadran et la barre ; par leur nom, le titre et le cadre.
    vue(projet(tmp_path / "w", {"Main": diagramme_des_reglages()}, nom="Reglages"), {"format": 2, "window": {"title": "Réglages", "w": 640, "h": 400, "kind": "desktop", "stop": "stop"}, "items": elements_des_reglages()}, {})
    code, out = filaire(outil, "build", "Reglages", cwd=tmp_path / "w", delai=600)
    assert code == 0 and "desktop_transport.cpp" not in out, out[-3000:]
    code, sortie, reglages, erreurs, dossier = joue("reglages", "voir:cadran=0 V\nclic:ecrire\nvoir:titre=Tension\nvoir:cadran=0.00 V\nvoir:barre=0.00\netat:ecrit.json\nfermer",
                                                    programme=str(tmp_path / "w" / "Reglages" / "build" / "bin" / "Reglages.exe"), args=())
    ecrit = releve(dossier, "ecrit")
    assert code == 0 and reglages == ["écrire = true", "stop = true"] and "scénario" not in erreurs, (sortie, erreurs)
    assert ecrit["scales"]["cadran"]["to"] == ecrit["scales"]["barre"]["to"] == 50 and ecrit["written"]["titre"] == {"text": "Tension"} and ecrit["items"]["cadre"]["rect"][0] == 120, ecrit

    # Les polices du poste. Trois familles qui n'existent nulle part, copies renommées d'une police d'ici : une dans le
    # dossier du système, une dans celui de l'utilisateur, une dans le dossier ajouté. Wine ne lit un nom accentué dans un
    # chemin de Linux que sous des paramètres régionaux en UTF-8 : le dossier ajouté n'a son accent que si ce poste en a.
    source = next((x for x in REGULIERES if os.path.exists(x)), None)
    if source:
        regions = subprocess.run(["locale", "-a"], capture_output=True, text=True).stdout.lower().split() if shutil.which("locale") else []
        accent = "c.utf8" in regions or "c.utf-8" in regions
        ajoute = tmp_path / ("polices d'été" if accent else "polices")
        systeme = os.path.join(env["WINEPREFIX"], "drive_c", "windows", "Fonts")
        perso = os.path.join(os.path.dirname(os.path.dirname(cache[0])), "Microsoft", "Windows", "Fonts")
        for d in (str(ajoute), systeme, perso):
            os.makedirs(d, exist_ok=True)
        ajoutee = "ajoutée.ttf" if accent else "ajoutee.ttf"
        police_renommee(source, os.path.join(systeme, "essai-systeme.ttf"), "Essai Système")
        police_renommee(source, os.path.join(perso, "essai-perso.ttf"), "Essai Perso")
        police_renommee(source, str(ajoute / ajoutee), "Essai Ajoutée")
        nommees = {"titre": {"font": "Essai Système", "italic": True}, "produit": {"font": "essai perso"}, "seuil": {"font": "Inconnue de tous, 'Essai Ajoutée'"}, "gain": {"font": "dejavu serif"}}
        code, sortie, reglages, erreurs, dossier = joue("polices", "voir:gain=3\nattendre:200\netat:a.json\nfermer",
                                                       milieu={"FILAIRE_BUREAU_POLICES": windows(str(ajoute)), **({"LC_ALL": "C.UTF-8"} if accent else {})},
                                                       items=[dict(e, **nommees.get(e["id"], {})) for e in decrite["items"]])
        assert code == 0 and "scénario" not in erreurs, (sortie, erreurs)
        vues = {nom: releve(dossier, "a")["looks"][nom] for nom in nommees}
        # Le titre, gras d'office et penché : la seule face de sa famille, épaissie et penchée faute de mieux.
        assert vues["titre"]["title"] == "essai-systeme.ttf (penchée) (épaissie)" and vues["produit"]["sans"] == "essai-perso.ttf" and vues["seuil"]["sans"] == ajoutee, vues
        # Celle que Wine tient de la machine : dans aucun de ces dossiers, DirectWrite dit où elle est.
        if os.path.exists("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"):
            assert not any("serif" in f.lower() for d in (systeme, perso, str(ajoute)) for f in os.listdir(d))
            assert vues["gain"]["sans"] == "DejaVuSerif.ttf" and vues["gain"]["title"].startswith("DejaVuSerif"), vues["gain"]
        # Les nombres : Consolas, du dossier du système ; Cascadia Code, puis Cascadia Mono, inscrites au registre sous un
        # chemin d'ailleurs, passent chacune devant ce qui la précède ici.
        inscrites = "HKLM\\Software\\Microsoft\\Windows NT\\CurrentVersion\\Fonts"
        ailleurs = tmp_path / "terminal"
        ailleurs.mkdir()
        police_renommee(source, os.path.join(systeme, "consola.ttf"), "Consolas")
        chasse_fixe = []
        for famille, fichier in ((None, "consola.ttf"), ("Cascadia Code", "code.ttf"), ("Cascadia Mono", "mono.ttf")):
            if famille:
                police_renommee(source, str(ailleurs / fichier), famille)
                code, _, erreurs = wine(env, "reg", "add", inscrites, "/v", famille + " (TrueType)", "/t", "REG_SZ", "/d", windows(str(ailleurs / fichier)), "/f")
                assert code == 0, erreurs
            code, sortie, _, erreurs, dossier = joue("nombres_" + fichier[:-4], "voir:gain=3\nattendre:200\netat:a.json\nfermer")
            assert code == 0 and "scénario" not in erreurs, (sortie, erreurs)
            chasse_fixe.append(releve(dossier, "a")["faces"]["mono"])
        assert chasse_fixe == ["consola.ttf", "code.ttf", "mono.ttf"]
        for famille in ("Cascadia Code", "Cascadia Mono"):
            wine(env, "reg", "delete", inscrites, "/v", famille + " (TrueType)", "/f")
        os.remove(os.path.join(systeme, "consola.ttf"))

    # Un geste appelle le VI de rappel de sa commande (tests/test_vue_bureau.py, test_les_vi_de_rappel : le même projet), et
    # « Quitter l'IHM », dans l'un d'eux, finit « Exécuter l'IHM » : le programme se termine avec sa fenêtre.
    vue(banc_des_rappels(tmp_path / "w", elements=[], nom="Rappels"), dessin_des_rappels(elements_des_rappels(), w=420, h=260, kind="desktop", end="close"), {})
    code, out = filaire(outil, "build", "Rappels", cwd=tmp_path / "w", delai=600)
    assert code == 0 and "desktop_transport.cpp" not in out, out[-3000:]
    code, sortie, reglages, erreurs, _ = joue("rappels", "voir:double=0.00\nclic:glisse@0.5,0.5\nvoir:double=10.00\nclic:mode\ntaper:3\ntouche:Entrée\nvoir:dernier=mode\nvoir:texte=3\nclic:quitter",
                                              programme=str(tmp_path / "w" / "Rappels" / "build" / "bin" / "Rappels.exe"), args=())
    assert code == 0 and reglages == ["consigne = 5", "mode = 3", "stop = true (armé)"] and "scénario" not in erreurs, (sortie, erreurs)
    assert sortie.replace("\r", "") == "code = 7\nfermée = false\n", sortie

    # La vraie souris, dans un bureau virtuel de Wine : le scénario ne fait qu'attendre et relever. Le programme y est
    # lancé par explorer.exe, qui ne lui donne pas de sortie : on lit ses relevés.
    def a_la_souris(nom, scenario, **reglages):
        dossier = tmp_path / nom
        dossier.mkdir()
        (dossier / "scenario.txt").write_text(scenario, encoding="utf-8")
        plus = {**ecran, "FILAIRE_BUREAU_SCRIPT": "@scenario.txt"}
        if reglages:
            (dossier / "vue.json").write_text(json.dumps(dict(decrite, **reglages), ensure_ascii=False), encoding="utf-8")
            plus["FILAIRE_BUREAU_VUE"] = "vue.json"
        p = subprocess.Popen([WINE, "explorer", "/desktop=essai,1000x700", windows(exe)], cwd=dossier, env={**env, **plus}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def x(*args):
            r = subprocess.run(["xdotool", *args], env=dict(os.environ, **ecran), capture_output=True, text=True, timeout=30)
            assert r.returncode == 0, (args, r.stderr)
            return r.stdout.strip()

        return p, dossier, x

    def pointe(x, grand, depart, zone=None, ou=(0.5, 0.5)):
        """Amène la souris dans le bureau virtuel : au milieu de la barre de titre de la fenêtre, sur sa croix, ou dans une zone de la vue."""
        fx, fy, largeur = depart["window"]["x"], depart["window"]["y"], depart["window"]["w"]
        if zone == "titre":
            cible = (fx + largeur // 2, fy - 12)
        elif zone == "croix":
            cible = (fx + largeur - 10, fy - 12)
        else:
            x0, y0, x1, y1 = depart["zones"][zone]
            cible = (fx + int(x0 + (x1 - x0) * ou[0]), fy + int(y0 + (y1 - y0) * ou[1]))
        x("mousemove", "--window", grand, str(cible[0]), str(cible[1]))
        time.sleep(0.15)
        return cible

    def tire(x, grand, depart):
        cx, cy = pointe(x, grand, depart, "titre")
        x("mousedown", "1")
        for k in range(1, 7):
            x("mousemove", "--window", grand, str(cx + 10 * k), str(cy + 7 * k))
            time.sleep(0.05)
        x("mouseup", "1")
        time.sleep(0.2)

    # Une fenêtre ordinaire : elle suit la souris (six pas de dix pixels à droite et de sept vers le bas) ; sa croix ferme
    # le programme. Le scénario relève la fenêtre quatre secondes après son premier relevé : le temps de la tirer.
    p, dossier, x = a_la_souris("libre", "voir:gain=2\nattendre:500\netat:a.json\nattendre:4000\netat:b.json\nattendre:60000")
    try:
        a = releve(dossier, "a", p)
        grand = x("search", "--onlyvisible", "--name", "^essai").split()[-1]
        tire(x, grand, a)
        b = releve(dossier, "b", p)
        assert (b["window"]["x"], b["window"]["y"]) == pytest.approx((a["window"]["x"] + 60, a["window"]["y"] + 42), abs=12) and b["ended"] is False, (a["window"], b["window"])
        pointe(x, grand, b, "croix")
        x("click", "1")
        assert p.wait(30) == 0
    finally:
        if p.poll() is None:
            p.kill()

    # Une fenêtre qui ne se déplace pas, à la croix inactive : tirée, elle reste ; sa croix ne ferme rien.
    p, dossier, x = a_la_souris("clouee", "voir:gain=2\nattendre:500\netat:a.json\nvoir:gain=10\nattendre:200\netat:b.json\nvoir:#fin=1\nattendre:200\netat:fin.json\nfermer", movable=False, closable=False)
    try:
        a = releve(dossier, "a", p)
        grand = x("search", "--onlyvisible", "--name", "^essai").split()[-1]
        tire(x, grand, a)
        pointe(x, grand, a, "croix")
        x("click", "1")
        time.sleep(0.3)
        pointe(x, grand, a, "gain", (0.99, 0.5))
        x("click", "1")
        b = releve(dossier, "b", p)
        assert (b["window"]["x"], b["window"]["y"], b["ended"], b["said"]["gain"]) == (a["window"]["x"], a["window"]["y"], False, "10"), (a["window"], b["window"])
        pointe(x, grand, a, "arret")
        x("click", "1")
        fin = releve(dossier, "fin", p)
        assert fin["ended"] is True and (fin["window"]["x"], fin["window"]["y"]) == (a["window"]["x"], a["window"]["y"])
        assert p.wait(30) == 0
    finally:
        if p.poll() is None:
            p.kill()


@pytest.fixture(scope="module")
def tableurs(tmp_path_factory, outil):
    """Le projet de tests/test_vue_bureau_tableur.py dans sa fenêtre de bureau, compilé une fois : l'environnement où il
    s'exécute, son dossier, son exécutable."""
    racine = tmp_path_factory.mktemp("tableurs")
    vue(projet(racine, {"Main": diagramme()}, types=TYPES, nom="Tableurs"), {"format": 8, "window": {"title": "Relevé", "w": 760, "h": 520, "stop": "arrêter", "kind": "desktop"}, "items": TABLEURS + [FAIT] + AUTRES}, {})
    code, out = filaire(outil, "build", "Tableurs", cwd=racine, delai=1200)
    assert code == 0, out[-3000:]
    return outil[1], str(racine / "Tableurs"), str(racine / "Tableurs" / "build" / "bin" / "Tableurs.exe")


@a_l_ecran
def test_la_fenetre_de_bureau_d_un_projet_textuel(tmp_path, outil, ecran):  # noqa: F811
    """Le four de DemoIHMTextuelle dans une fenêtre de bureau, sous Windows : le « main » du projet a le premier fil, la fenêtre le
    sien, et les mêmes gestes qu'en face (tests/test_vue_bureau_textuel.py) y font la même chose."""
    d = fenetre_de(shutil.copytree(os.path.join(ROOT, "examples", "DemoIHMTextuelle"), str(tmp_path / "DemoIHMTextuelle")), kind="desktop")
    code, out = filaire(outil, "build", "DemoIHMTextuelle", cwd=tmp_path, delai=1200)
    assert code == 0 and "warning" not in out, out[-3000:]
    exe = os.path.join(d, "build", "bin", "DemoIHMTextuelle.exe")
    assert sous_systeme(exe) == 2 and os.path.exists(exe[:-4] + ".licences.txt")
    assert a_la_fin(exe, "x86_64-w64-mingw32-objdump") == {OUVRE}
    gestes = [x.strip() + {"etat": ".json", "capture": ".bmp"}.get(x.strip().split(":")[0], "") for x in FOUR.strip().splitlines()]
    (tmp_path / "scenario.txt").write_text("\n".join(gestes), encoding="utf-8")
    code, sortie, erreurs = wine(outil[1], exe, cwd=tmp_path, delai=120, **ecran, FILAIRE_BUREAU_SCRIPT="@scenario.txt")
    assert (code, sortie) == (0, "") and "scénario" not in erreurs, (code, sortie, erreurs)
    chaud, ferme = releve(tmp_path, "chaud"), releve(tmp_path, "ferme")
    assert chaud["said"]["Log"].splitlines()[0] == "20 °C\tLe four chauffe." and int(chaud["said"]["Temperature"].split()[0]) > 25
    assert ferme["windows"]["About"]["open"] is False and ferme["said"]["Log"] == "tableau vide"


def test_un_tableur_et_un_arbre_de_bureau(tmp_path, tableurs, ecran):
    """Un tableur et un arbre dans une fenêtre de bureau, sous Windows : le programme et les gestes de
    tests/test_vue_bureau_tableur.py, qui en joue le reste. On y règle une case, un choix dans sa liste ; on copie des cases
    et on les colle ailleurs, par le presse-papiers de Windows ; on choisit une branche.

    Deux réglages de Windows, lus dans son registre : la virgule décimale — les nombres copiés la prennent, et se
    recollent — et le temps que laisse un double-clic. Deux clics à 0,7 s l'un de l'autre n'ouvrent pas de saisie quand
    Windows laisse 0,5 s ; ils en ouvrent une quand l'utilisateur a réglé 1,2 s."""
    env, projet_, exe = tableurs
    texte_ = {"id": "texte", "kind": "text", "var": "texte", "x": 260, "y": 330, "w": 220, "h": 100, "lines": 3}
    plan = {"id": "plan", "kind": "tree", "var": "choix", "x": 500, "y": 10, "w": 240, "h": 180, "nodes": ARBRE}
    nom = {"id": "nom", "kind": "field", "var": "luchoix", "x": 260, "y": 460, "w": 200}
    decrite = {**vue_json(projet_), "items": [*[e for e in TABLEURS if e["id"] in ("voies", "lues", "grille", "chemins")], texte_, plan, nom, FAIT]}
    scenario = """
        voir:fait=0
        etat:depart.json
        clic:voies/0/1
        taper:72,5
        touche:Entrée
        double:voies/1/3
        attendre:100
        etat:liste.json
        touche:Haut
        touche:Entrée
        clic:voies/0/0
        clic:Maj+voies/1/1
        touche:Ctrl+C
        clic:grille/0/1
        touche:Ctrl+V
        etat:colle.json
        clic:texte
        touche:Ctrl+V
        touche:Tab
        etat:texte.json
        clic:plan/3/repere
        clic:plan/4
        voir:nom=debit
        etat:arbre.json
        etat:ecrire1.json
        voir:fait=1
        etat:ecrit.json
        clic:voies/0/0
        attendre:480
        clic:voies/0/0
        attendre:100
        etat:lent.json
        fermer
    """
    registre = lambda cle, valeur, dite: wine(env, "reg", "add", "HKCU\\Control Panel\\" + cle, "/v", valeur, "/t", "REG_SZ", "/d", dite, "/f")  # noqa: E731
    for virgule, delai in ((".", "500"), (",", "1200")):
        assert registre("International", "sDecimal", virgule)[0] == 0 == registre("Mouse", "DoubleClickSpeed", delai)[0]
        dossier = tmp_path / delai
        dossier.mkdir()
        for fichier, dit in (("scenario.txt", "\n".join(x.strip() for x in scenario.strip().splitlines())), ("vue.json", json.dumps(decrite, ensure_ascii=False)),
                             ("valeurs.json", json.dumps({"0": {"voies": VOIES}, "1": {"chemins": ["un", "deux"]}}))):
            (dossier / fichier).write_text(dit, encoding="utf-8")
        code, sortie, erreurs = wine(env, exe, cwd=dossier, delai=120, **ecran, FILAIRE_BUREAU_SCRIPT="@scenario.txt", FILAIRE_BUREAU_VUE="vue.json", FILAIRE_BUREAU_TRACE="1")
        assert code == 0 and "scénario" not in erreurs, (sortie, erreurs)
        depart, liste, colle, texte_colle, arbre, ecrit, lent = (releve(dossier, n) for n in ("depart", "liste", "colle", "texte", "arbre", "ecrit", "lent"))
        assert lignes(depart, "voies") == CASES and titres(depart, "voies") == ["nom", "valeur", "active", "mode", "rang", "origine"] and depart["zones"]["voies/0/0"] == [54, 56, 153, 79]
        assert saisie(liste, "voies") == ["Manuel", "", "liste"] and lignes(colle, "voies")[:2] == [["Moteur", "72.5", *CASES[0][2:]], ["Pompe", "-3.25", "faux", "Arrêt", *CASES[1][4:]]]
        # « Moteur » et « Pompe » ne sont pas des nombres : ces cases gardent les leurs ; 72.5 et -3.25 ont passé, avec l'une ou l'autre marque.
        assert lignes(colle, "grille") == [["1", "2", "72.5"], ["4", "5.5", "-3.25"]] and choix(colle, "grille") == "0.1-1.2"
        assert texte_colle["said"]["texte"] == "Moteur\t72.5\nPompe\t-3.25".replace(".", virgule)
        assert branches(arbre, "plan") == ["▾ Moteur", "  · Vitesse", "  · Couple", "▾ Pompe", "  · Débit ● ◻", "  ▸ Pression", "· Journal"]
        assert lignes(ecrit, "chemins") == [["un"], ["deux"]] and (saisie(lent, "voies") is not None) == (delai == "1200"), (delai, lent["tables"]["voies"])
    for cle, valeur in (("International", "sDecimal"), ("Mouse", "DoubleClickSpeed")):
        wine(env, "reg", "delete", "HKCU\\Control Panel\\" + cle, "/v", valeur, "/f")


@a_l_ecran
def test_les_fichiers_d_une_fenetre_de_bureau(tmp_path, outil, ecran):
    """L'explorateur de fichiers et le petit dossier d'un champ dans une fenêtre de bureau, sous Windows : le programme de
    tests/test_vue_bureau_fichiers.py, qui en joue le reste. Les lecteurs, sous « Ce PC » ; un chemin que le diagramme écrit avec des
    « / », dans une autre casse, avec un point à la fin d'un nom de dossier ; la vraie boîte des fichiers de Windows, ouverte devant
    la fenêtre et validée au clavier."""
    env = outil[1]
    projet_ = programme_des_fichiers(tmp_path / "w", "Fichiers", "desktop")
    code, out = filaire(outil, "build", "Fichiers", cwd=tmp_path / "w", delai=1200)
    assert code == 0, out[-3000:]
    d = tmp_path / "Mesures"
    (d / "archives").mkdir(parents=True)
    for nom in ("essai 1.csv", "Essai 2.csv", "notes.txt"):
        (d / nom).write_text("x", encoding="utf-8")
    ici = windows(str(d))
    champ = lambda nom, y, **plus: {"id": nom, "kind": "text", "var": nom, "x": 460, "y": y, "w": 420, "hideLabel": True, **plus}  # noqa: E731
    elements = [{"id": "x", "kind": "files", "var": "fichier", "x": 10, "y": 10, "w": 440, "h": 280, "hideLabel": True, "root": ici}, champ("lire", 10), champ("cible", 50), champ("lu_fichier", 90), champ("lu_lire", 130),
                {"id": "aller", "kind": "button", "var": "aller", "x": 460, "y": 170, "w": 100}]
    autrement = ici.replace("\\", "/").lower() + "./notes.txt"                                       # Windows laisse tomber ce point
    scenario = f"""
        voir:x~notes.txt
        clic:x/1
        voir:lu_fichier={ici}\\essai 1.csv
        etat:choisi.json
        clic:cible
        taper:C:/windows/
        touche:Entrée
        clic:aller
        voir:x~users
        etat:lecteur.json
        clic:cible
        touche:Ctrl+A
        taper:{autrement}
        touche:Entrée
        clic:aller
        voir:x~notes.txt
        etat:autrement.json
        clic:lire/parcourir
        voir:lu_lire={ici}\\Essai 2.csv
        etat:boite.json
        fermer
    """
    dossier = tmp_path / "passe"
    dossier.mkdir()
    (dossier / "scenario.txt").write_text("\n".join(x.strip() for x in scenario.strip().splitlines()), encoding="utf-8")
    (dossier / "vue.json").write_text(json.dumps({**vue_json(projet_), "items": elements}, ensure_ascii=False), encoding="utf-8")
    windows_neuf(env)
    with open(dossier / "dit.txt", "wb") as f:
        p = subprocess.Popen([WINE, str(tmp_path / "w" / "Fichiers" / "build" / "bin" / "Fichiers.exe")], cwd=dossier, stdin=subprocess.DEVNULL, stdout=f, stderr=f,
                             env={**env, **ecran, "FILAIRE_BUREAU_SCRIPT": "@scenario.txt", "FILAIRE_BUREAU_VUE": "vue.json", "FILAIRE_BUREAU_TRACE": "1"})
    try:
        code = mene_la_boite(p, "Choisir un fichier", [("key", "ctrl+a"), ("type", ici + "\\Essai 2.csv"), ("key", "Return")], dict(os.environ, **ecran), 90)
        dit = (dossier / "dit.txt").read_text(encoding="utf-8")
        assert code == 0 and "scénario" not in dit, dit
    finally:
        if p.poll() is None:
            p.kill()
    choisi, lecteur, autre, boite = (releve(dossier, n)["files"]["x"] for n in ("choisi", "lecteur", "autrement", "boite"))
    assert (choisi["folder"], choisi["steps"][:2], choisi["steps"][-1], choisi["chosen"]) == (ici, ["Ce PC", "Z:"], "Mesures", "essai 1.csv")
    assert (lecteur["folder"], lecteur["steps"], lecteur["chosen"], lecteur["rises"]) == ("C:\\", ["Ce PC", "C:"], None, True)
    # Le dossier se lit tel que le diagramme l'a écrit ; sa ligne est choisie quand même.
    assert (autre["folder"], autre["chosen"]) == (ici.lower(), "notes.txt") and boite["chosen"] == "notes.txt"


@a_l_ecran
def test_une_fenetre_de_bureau_ne_tourne_pas_a_vide(tmp_path, tableurs, ecran):
    """D'une image à la suivante, la fenêtre attend, et ne fait rien d'autre. Sous Windows, SDL compte ses attentes en
    millièmes de seconde entiers, arrondis par défaut : la fin du dernier se passait à tourner à vide — treize mille tours par
    seconde pour soixante images, sur le PC de l'utilisateur, le 30 décembre ; ici, quatre à cinq par image au lieu de deux."""
    env, _, exe = tableurs
    (tmp_path / "scenario.txt").write_text("voir:fait=-1\n" + "exposer\nattendre:1\n" * 60 + "fermer", encoding="utf-8")
    code, _, erreurs = wine(env, exe, cwd=tmp_path, delai=120, **ecran, FILAIRE_BUREAU_SCRIPT="@scenario.txt", FILAIRE_BUREAU_CHRONO="1")
    images, tours = (int(x) for x in re.search(r"IHM : (\d+) images et (\d+) tours de boucle", erreurs).groups())
    assert code == 0 and "scénario" not in erreurs and images > 100 and tours < 3 * images, erreurs


@a_l_ecran
def test_une_fenetre_de_bureau_prend_un_signe_ailleurs(tmp_path, tableurs, ecran):
    """Un signe que Cascadia Mono n'a pas — le « ⁻ » de « s⁻¹ », une espace fine — se prend, sous Windows, dans Consolas, puis
    dans la police de la fenêtre, puis dans Segoe UI Symbol (tests/test_vue_bureau.py,
    test_un_signe_que_la_police_des_nombres_n_a_pas, pour le reste). Ici, trois polices de la machine tiennent leur place, dans
    le dossier de polices de Windows : la première n'a ni « ℓ », ni « ⤀ » ; la deuxième a « ℓ » ; la troisième, « ⤀ ». Aucune
    n'a « 漢 », qui montre ce qui s'écrit à la place d'un signe absent."""
    env, projet_, exe = tableurs
    dejavu = [f"/usr/share/fonts/truetype/dejavu/{x}.ttf" for x in ("DejaVuSansMono", "DejaVuSans", "DejaVuSerif")]
    if not all(os.path.exists(x) for x in dejavu):
        pytest.skip("ce poste n'a pas les polices DejaVu, dont l'essai se sert")
    polices = os.path.join(env["WINEPREFIX"], "drive_c", "windows", "Fonts")
    os.makedirs(polices, exist_ok=True)
    signes = {"consolas": "ℓ", "symboles": "⤀", "absent": "漢"}
    decrite = {**vue_json(projet_), "items": [{"id": nom, "kind": "label", "x": 20 + 100 * k, "y": 20, "text": signe, "size": 30, "font": "mono", "bold": False} for k, (nom, signe) in enumerate(signes.items())]}
    (tmp_path / "vue.json").write_text(json.dumps(decrite, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "scenario.txt").write_text("attendre:500\netat:a.json\ncapture:a.bmp\nfermer", encoding="utf-8")
    copies = [os.path.join(polices, x) for x in ("CascadiaMono.ttf", "consola.ttf", "seguisym.ttf")]
    assert not any(os.path.exists(x) for x in copies)
    try:
        for source, copie in zip(dejavu, copies):
            shutil.copyfile(source, copie)
        code, _, erreurs = wine(env, exe, cwd=tmp_path, delai=120, **ecran, FILAIRE_BUREAU_SCRIPT="@scenario.txt", FILAIRE_BUREAU_VUE="vue.json")
    finally:
        for copie in copies:
            if os.path.exists(copie):
                os.remove(copie)
    assert code == 0 and "scénario" not in erreurs, erreurs
    etat, image = releve(tmp_path, "a"), Image(str(tmp_path / "a.bmp"))
    papier = image.pixel(2, 2)
    encre = {nom: frozenset((i, j) for i in range(60) for j in range(60) if image.pixel(20 + 100 * k + i, 10 + j) != papier) for k, nom in enumerate(signes)}
    assert etat["faces"]["mono"] == "CascadiaMono.ttf" and all(len(x) > 40 for x in encre.values()) and len(set(encre.values())) == 3, (etat["faces"], {n: len(x) for n, x in encre.items()})


@a_l_ecran
def test_plusieurs_fenetres_de_bureau(tmp_path, outil, ecran):
    """Le banc de tests/test_vue_bureau_fenetres.py sous Windows, à la vraie souris, dans un bureau virtuel de Wine. Une fenêtre
    qui ne dépend d'aucune est une vraie fenêtre de Windows : ouverte au départ, elle est devant celle du programme, qui garde le
    clavier. Le premier clic y agit, sans qu'il faille d'abord l'activer ; sa barre de titre la déplace ; sa croix la ferme, et
    rend le clavier. Rouverte, elle est où on l'avait menée ; recliquer au même endroit, sans avoir bougé la souris, compte. Une
    modale retient les deux : un clic dans l'autre ramène à elle. Celle qui s'ouvre plus tard a le coin de son cadre à la place
    que disent ses réglages.

    Ses réglages, lus dans ce que Windows en dit : sans croix, clouée, de taille fixe, au premier plan ; la croix est rendue
    quand le diagramme finit."""
    _, env = outil
    d = programme_du_banc(str(tmp_path), "Banc", kind="desktop")
    code, out = filaire(outil, "build", "Banc", cwd=tmp_path, delai=1200)
    assert code == 0, out[-3000:]
    exe, decrite = os.path.join(d, "build", "bin", "Banc.exe"), vue_json(d)

    def avec(*commandes, **cles):
        items = [dict(e, **cles) if e["id"] == "Journal" else e for e in decrite["items"]]
        return dict(decrite, items=[*items, *[{"id": "c_" + c, "kind": "switch", "var": c, "x": 20 + 100 * k, "y": 170} for k, c in enumerate(commandes)]])

    def pose(nom, scenario, modele):
        dossier = tmp_path / nom
        dossier.mkdir()
        (dossier / "scenario.txt").write_text(scenario, encoding="utf-8")
        (dossier / "vue.json").write_text(json.dumps(modele, ensure_ascii=False), encoding="utf-8")
        return dossier, {**ecran, "FILAIRE_BUREAU_SCRIPT": "@scenario.txt", "FILAIRE_BUREAU_VUE": "vue.json"}

    dossier, plus = pose("reglee", "voir:#ouvertes=Journal\nattendre:300\netat:a.json\nfermer:Journal\nattendre:200\nclic:c_stop\nvoir:#fin=1\nattendre:200\netat:b.json\n"
                                   "fermer:Journal\nvoir:#ouvertes=\nfermer", avec("stop", closable=False, movable=False, resizable=False, top=True))
    code, _, erreurs = wine(env, exe, cwd=dossier, delai=120, **plus)
    assert code == 0 and "scénario" not in erreurs, erreurs
    for nom, grisee in (("a", True), ("b", False)):
        f = releve(dossier, nom)["apart"]["Journal"]["window"]
        assert (f["win32"]["closeGreyed"], f["win32"]["moveInMenu"], f["resizable"], f["top"]) == (grisee, False, False, True), (nom, f)
        assert not f["win32"]["style"] & WS_THICKFRAME and f["win32"]["exstyle"] & WS_EX_TOPMOST

    etapes = ["voir:#ouvertes=Journal", "attendre:700", "etat:e0.json", "voir:e_mode=vrai", "attendre:100", "etat:e1.json", "attendre:1500", "etat:e2.json"]
    for k in range(3, 7):
        etapes += ["voir:#ouvertes=" + ("" if k % 2 else "Journal"), "attendre:300", f"etat:e{k}.json", *(["fermer:Journal"] if k == 4 else [])]
    etapes += ["voir:#ouvertes=Journal,Question", "attendre:300", "etat:e7.json", "voir:e_reponse=oui", "attendre:200", "etat:e8.json", "voir:#ouvertes=Journal,Outils", "attendre:300", "etat:e9.json"]
    dossier, plus = pose("souris", "\n".join(etapes) + "\nfermer", avec("journalise"))
    p = subprocess.Popen([WINE, "explorer", "/desktop=essai,1200x760", windows(exe)], cwd=dossier, env={**env, **plus}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def x(*args):
        r = subprocess.run(["xdotool", *args], env=dict(os.environ, **ecran), capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, (args, r.stderr)
        return r.stdout.strip()

    def clic(e, fenetre, zone, fx=0.5, fy=0.5):
        dans = e["apart"][fenetre] if fenetre else e
        x0, y0, x1, y1 = dans["zones"][zone]
        x("mousemove", "--window", grand, str(int(dans["window"]["x"] + x0 + (x1 - x0) * fx)), str(int(dans["window"]["y"] + y0 + (y1 - y0) * fy)), "click", "1")

    def place(e):
        return tuple(e["apart"]["Journal"]["window"][k] for k in "xywh")

    try:
        e = releve(dossier, "e0", p)
        grand = x("search", "--onlyvisible", "--name", "^essai").split()[-1]
        assert e["active"] == "" and e["apart"]["Journal"]["title"] == "Journal"
        clic(e, "Journal", "e_mode")
        e = releve(dossier, "e1", p)
        assert (e["active"], e["apart"]["Journal"]["focus"]) == ("Journal", "e_mode")
        a = place(e)
        x("mousemove", "--window", grand, str(a[0] + 100), str(a[1] - 12), "mousedown", "1")
        for k in range(1, 9):
            x("mousemove", "--window", grand, str(a[0] + 100 - 15 * k), str(a[1] - 12 + 10 * k))
            time.sleep(0.05)
        x("mouseup", "1")
        e = releve(dossier, "e2", p)
        b = place(e)
        assert b[:2] == pytest.approx((a[0] - 120, a[1] + 80), abs=12) and b[2:] == a[2:] == (360, 200)
        x("mousemove", "--window", grand, str(b[0] + b[2] - 10), str(b[1] - 12), "click", "1")
        e = releve(dossier, "e3", p)
        assert e["active"] == "" and e["apart"] == {}
        clic(e, "", "c_journalise")
        e = releve(dossier, "e4", p)
        assert e["active"] == "Journal" and place(e) == b
        assert releve(dossier, "e5", p)["active"] == ""
        x("click", "1")
        e = releve(dossier, "e6", p)
        assert e["active"] == "Journal" and place(e) == b
        clic(e, "Journal", "Interroge")
        e = releve(dossier, "e7", p)
        assert (e["active"], e["modal"], e["focus"], e["apart"]["Journal"]["still"]) == ("", "Question", "e_reponse", True)
        clic(e, "Journal", "Journal", 0.5, 0.95)
        time.sleep(0.3)
        x("type", "oui")
        x("key", "Return")
        e = releve(dossier, "e8", p)
        assert (e["active"], e["said"]["e_reponse"]) == ("", "oui")
        clic(e, "", "Question/#croix")
        time.sleep(0.3)
        clic(e, "", "Barre/fenetres")
        time.sleep(0.3)
        x("mousemove_relative", "0", "28", "click", "1")
        f = releve(dossier, "e9", p)["apart"]["Outils"]["window"]
        assert (f["w"], f["h"]) == (320, 220) and 0 < f["x"] - 700 <= 10 and 20 <= f["y"] - 80 <= 40, f
        assert p.wait(30) == 0                                      # la fenêtre du programme se ferme, les autres avec elle
    finally:
        if p.poll() is None:
            p.kill()


def test_bibliotheque_windows(tmp_path, outil):
    """DemoBibliotheque sous Windows : l'outil produit la DLL, sa bibliothèque d'importation, son .def et son en-tête, puis la
    .lib ; programme/appel.cpp, compilé à part, appelle l'une et l'autre. La DLL se suffit : elle ne demande aucune DLL de
    MinGW. Elle se charge aussi à la main, sans bibliothèque d'importation (LoadLibrary), d'un programme d'un autre tas."""
    d = tmp_path / "DemoBibliotheque"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoBibliotheque"), d)
    code, out = filaire(outil, "build", "DemoBibliotheque", cwd=tmp_path)
    assert code == 0 and "-shared" in out and "DemoBibliotheque.dll\n" in out and "-fPIC" not in out, out[-1500:]
    code, out = filaire(outil, "build", "DemoBibliotheque", "--sortie", "lib", cwd=tmp_path)
    assert code == 0 and "rcs" in out and "DemoBibliotheque.lib\n" in out, out[-1500:]
    code, out = filaire(outil, "build", "DemoBibliotheque", cwd=tmp_path)
    assert code == 0 and "Déjà compilé" in out, out
    bin_ = d / "build" / "bin"
    assert {"DemoBibliotheque.dll", "libDemoBibliotheque.dll.a", "DemoBibliotheque.def", "DemoBibliotheque.lib", "DemoBibliotheque.h"} == set(os.listdir(bin_))
    objdump = subprocess.run(["x86_64-w64-mingw32-objdump", "-p", str(bin_ / "DemoBibliotheque.dll")], capture_output=True, text=True, check=True).stdout
    assert {x.lower() for x in re.findall(r"DLL Name: (\S+)", objdump)} <= {"kernel32.dll", "msvcrt.dll"}, objdump[:3000]
    fonctions = ["DemoBibliotheque_" + f for f in ("Corriger", "Libelle", "Statistiques", "free", "last_error", "last_error_code")]
    assert re.findall(r"^\s+(DemoBibliotheque_\w+)", (bin_ / "DemoBibliotheque.def").read_text(), re.M) == fonctions
    attendu = "corrigees : 10.5 10.75 10.25 11\nmoyenne = 10.625, maximum = 11\nU_alim = 10.62 V\n" \
              "serie vide : 1, erreur 10, la série de mesures est vide (VI « Statistiques », bloc l)\n"
    source = [str(d / "programme" / "appel.cpp"), "-I", str(bin_), "-Wall", "-Wextra", "-Werror"]
    for nom, lien in (("avec_dll", [str(bin_ / "libDemoBibliotheque.dll.a")]), ("avec_lib", [str(bin_ / "DemoBibliotheque.lib")])):
        exe = (bin_ if nom == "avec_dll" else tmp_path) / (nom + ".exe")       # avec la .lib, le programme est seul dans son dossier
        r = subprocess.run([GXX, "-static", *source, *lien, "-o", str(exe)], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr[:3000]
        assert wine(outil[1], str(exe)) == (0, attendu, ""), nom
    charge = tmp_path / "charge.c"
    charge.write_text("""#include <windows.h>
#include <stdint.h>
#include <stdio.h>
typedef int32_t (*libelle_t)(const char*, double, char**);
typedef void (*libere_t)(void*);
int main(void)
{
    HMODULE m = LoadLibraryA("DemoBibliotheque.dll");
    libelle_t libelle = m ? (libelle_t)(void*)GetProcAddress(m, "DemoBibliotheque_Libelle") : NULL;
    libere_t libere = m ? (libere_t)(void*)GetProcAddress(m, "DemoBibliotheque_free") : NULL;
    char* texte = NULL;
    if (!libelle || !libere || libelle("I", 1.5, &texte) != 0) return 1;
    printf("%s\\n", texte);
    libere(texte);
    return FreeLibrary(m) ? 0 : 2;
}
""")
    r = subprocess.run([GXX.replace("g++", "gcc"), "-static", str(charge), "-o", str(bin_ / "charge.exe")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    assert wine(outil[1], str(bin_ / "charge.exe")) == (0, "I = 1.50 V\n", "")


HOTE = r"""// Un programme cible : il charge pilote64.dll par son nom, l'appelle, et dit ce que Windows sait d'elle.
#include <windows.h>
#include <cstdint>
#include <cstdio>
#include <string>
static std::string utf8(const wchar_t* w)
{
    char t[1024];
    return WideCharToMultiByte(CP_UTF8, 0, w, -1, t, sizeof t, nullptr, nullptr) ? t : "?";
}
int main()
{
    int argc = 0;
    wchar_t** argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    for (int i = 1; i < argc; ++i) std::printf("[%s]", utf8(argv[i]).c_str());
    wchar_t text[1024];
    GetCurrentDirectoryW(1024, text);
    std::printf("\ndans %s\n", utf8(text).c_str());
    std::printf("BANC_NOM = %s\n", GetEnvironmentVariableW(L"BANC_NOM", text, 1024) ? utf8(text).c_str() : "-");
    HMODULE m = LoadLibraryW(L"pilote64.dll");
    if (!m) return 3;
    GetModuleFileNameW(m, text, 1024);
    std::printf("chargée de %s\n", utf8(text).c_str());
    const auto libelle = reinterpret_cast<int32_t (*)(const char*, double, char**)>(reinterpret_cast<void*>(GetProcAddress(m, "DemoBibliotheque_Libelle")));
    char* rendu = nullptr;
    if (!libelle || libelle("I", 1.5, &rendu) != 0) return 4;
    std::printf("%s\n", rendu);
    std::printf("icône %s\n", FindResourceW(m, MAKEINTRESOURCEW(1), reinterpret_cast<LPCWSTR>(RT_GROUP_ICON)) ? "oui" : "non");
    static char infos[8192];
    void* valeur = nullptr;
    UINT taille = 0;
    GetModuleFileNameW(m, text, 1024);
    if (!GetFileVersionInfoW(text, 0, sizeof infos, infos)) return 5;
    for (const wchar_t* cle : {L"ProductName", L"CompanyName", L"FileVersion", L"OriginalFilename"})
        if (VerQueryValueW(infos, (std::wstring(L"\\StringFileInfo\\040c04b0\\") + cle).c_str(), &valeur, &taille)) std::printf("%s = %s\n", utf8(cle).c_str(), utf8(static_cast<wchar_t*>(valeur)).c_str());
    if (VerQueryValueW(infos, L"\\", &valeur, &taille)) std::printf("%lu.%lu\n", static_cast<VS_FIXEDFILEINFO*>(valeur)->dwFileVersionMS >> 16, static_cast<VS_FIXEDFILEINFO*>(valeur)->dwFileVersionMS & 0xFFFF);
    return 0;
}
"""


def test_un_programme_cible_et_des_options(tmp_path, outil):
    """Un projet DLL avec ses options, sous Windows : le nom du fichier, l'icône (une image PNG) et la version que windres y met,
    des étapes pour cmd, la copie du résultat. « filaire run » compile la DLL et lance le programme cible, qui la trouve par son
    nom dans le PATH ; une autre à côté de lui est annoncée ; un programme cible en 32 bits aussi. Puis un programme sans console,
    à qui il manque une DLL : le code de Windows est expliqué ; la DLL copiée à côté, il tourne."""
    d = tmp_path / "Été" / "DemoBibliotheque"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoBibliotheque"), d)
    (d / "banc").mkdir()
    ecrit(str(tmp_path / "hote.cpp"), HOTE)
    hote = d / "banc" / "hote.exe"
    r = subprocess.run([GXX, "-static", "-Wall", "-Wextra", "-Werror", str(tmp_path / "hote.cpp"), "-o", str(hote), "-lversion"], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:3000]
    ecrit(str(d / "logo.png"), png(48))
    options = {"build": {"name": "pilote64", "icon": "logo.png", "version": {"number": "2.1", "product": "Banc « été »", "company": "Atelier"}, "warnings": "extra", "copy": "livré",
                         "before": ["echo %FILAIRE_MODE%> avant.txt"], "after": ['copy /y "${FILAIRE_SORTIE}" "copie de la dll.bin" >nul', "g++ --version"]},
               "run": {"program": "banc\\hote", "args": '--gain 2 "un deux" "C:\\banc\\"', "env": {"BANC_NOM": "été %FILAIRE_MODE%"}}}
    regle(str(d), format=3, **options)
    code, out = filaire(outil, "run", windows(str(d)))
    ici = windows(str(d))
    assert code == 0 and "windres.exe --include-dir gen -O coff gen/ressources.rc obj/release-dll/ressources.o" in out, out[-3000:]
    assert out.splitlines()[-11:] == [
        '[--gain][2][un deux][C:\\banc\\]', f"dans {ici}\\banc", "BANC_NOM = été release", f"chargée de {ici}\\build\\bin\\pilote64.dll", "I = 1.50 V", "icône oui",
        "ProductName = Banc « été »", "CompanyName = Atelier", "FileVersion = 2.1", "OriginalFilename = pilote64.dll", "2.1"], out[-3000:]
    assert (d / "avant.txt").read_text().strip() == "release"
    assert (d / "copie de la dll.bin").read_bytes() == (d / "build" / "bin" / "pilote64.dll").read_bytes() == (d / "livré" / "pilote64.dll").read_bytes()
    # Une autre DLL du même nom à côté du programme cible : Windows la prendrait. Et un programme cible en 32 bits.
    (d / "banc" / "pilote64.dll").write_bytes((d / "build" / "bin" / "pilote64.dll").read_bytes() + b"ancienne")
    code, out = filaire(outil, "run", windows(str(d)))
    assert code == 0 and "Une autre « pilote64.dll » est à côté du programme cible" in out and f"chargée de {ici}\\banc\\pilote64.dll" in out, out[-3000:]
    octets = bytearray(hote.read_bytes())
    pe = int.from_bytes(octets[0x3C:0x40], "little")
    octets[pe + 4:pe + 6] = b"\x4c\x01"
    (d / "banc" / "vieux.exe").write_bytes(bytes(octets))
    regle(str(d), run={"program": "banc/vieux.exe"})
    code, out = filaire(outil, "run", windows(str(d)))
    assert code != 0 and "Le programme cible est en 32 bits, et « pilote64.dll » en 64 bits : il ne pourra pas la charger." in out, out[-2000:]

    # Un programme lié à une DLL de vendor/bin.
    p = str(tmp_path / "Lie")
    make_project(str(tmp_path), {"Main": ([noeud_de_code("c", 0, 0, '#include "calcul.h"\n#include <cstdio>\nstd::printf("%d\\n", calcul(21));')], [])}, name="Lie")
    for dossier in ("include", "lib", "bin"):
        os.makedirs(os.path.join(p, "vendor", dossier))
    ecrit(os.path.join(p, "vendor", "include", "calcul.h"), 'extern "C" __declspec(dllimport) int calcul(int x);\n')
    ecrit(str(tmp_path / "calcul.c"), "__declspec(dllexport) int calcul(int x) { return 2 * x; }\n")
    subprocess.run([GXX.replace("g++", "gcc"), "-shared", str(tmp_path / "calcul.c"), "-o", os.path.join(p, "vendor", "bin", "calcul.dll"),
                    "-Wl,--out-implib," + os.path.join(p, "vendor", "lib", "libcalcul.dll.a")], check=True, timeout=300)
    liaison = {"includes": ["vendor\\include"], "libdirs": ["vendor\\lib"], "libs": ["calcul"]}
    regle(p, format=3, build=liaison)
    code, out = filaire(outil, "run", windows(p))
    assert code != 0 and "il lui manque une DLL" in out, out[-2000:]
    os.makedirs(os.path.join(p, "notices", "fr"))
    ecrit(os.path.join(p, "notices", "fr", "lisez-moi.txt"), "à lire")
    regle(p, build={**liaison, "files": ["vendor/bin/*.dll", "notices\\", windows(p), "C:\\"], "window": True, "icon": "../Été/DemoBibliotheque/logo.png"})
    code, out = filaire(outil, "run", windows(p))
    assert code == 0 and out.splitlines()[-1] == "42" and " -mwindows" in out and "mais c'est un disque entier : C:\\" in out, out[-2000:]
    assert sous_systeme(os.path.join(p, "build", "bin", "Lie.exe")) == 2
    # Les dossiers copiés à côté gardent leur nom ; celui du projet, sans ce que la compilation écrit.
    assert os.path.exists(os.path.join(p, "build", "bin", "notices", "fr", "lisez-moi.txt"))
    assert sorted(os.listdir(os.path.join(p, "build", "bin", "Lie"))) == ["Main.vi.json", "notices", "project.json", "vendor"]
    code, out = filaire(outil, "clean", windows(p))
    assert code == 0 and "Gardé" not in out and not os.path.exists(os.path.join(p, "build")), out


@pytest.mark.skipif(not shutil.which("i686-w64-mingw32-g++-posix"), reason="il faut g++-mingw-w64-i686-posix")
def test_une_dll_en_32_bits(tmp_path, outil):
    """Un projet DLL en 32 bits, sous Windows, avec deux MinGW-w64 dépliés côte à côte : le compilateur choisi est dans « mingw64 »,
    l'autre dans « mingw32 ». Tant qu'il manque, l'outil dit où le déplier. La DLL, son icône et sa version sont en 32 bits ; un
    programme cible en 32 bits la charge et l'appelle ; « clean » ne laisse rien."""
    exe, env = outil
    substitut = tmp_path / "passe-plats"                                               # tests/wine/run.sh, sous ses deux noms
    (substitut / "st").mkdir(parents=True)
    for nom in ("run.sh", "run32.sh"):
        shutil.copy(os.path.join(ROOT, "tests", "wine", "run.sh"), substitut / nom)
        os.chmod(substitut / nom, 0o755)
    ailleurs = tmp_path / "compilateur"
    gxx = os.path.join(env["GXX_SHIM_DIR"], "g++.exe")

    def deplie(nom):
        (ailleurs / nom / "bin").mkdir(parents=True)
        for programme in ("g++.exe", "ar.exe", "windres.exe"):
            shutil.copy(gxx, ailleurs / nom / "bin" / programme)
        return windows(str(ailleurs / nom / "bin" / "g++.exe"))
    deux = exe, {**env, "GXX_SHIM_DIR": str(substitut), "FILAIRE_GXX": deplie("mingw64")}
    d = tmp_path / "Été" / "DemoBibliotheque"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoBibliotheque"), d)
    ecrit(str(d / "logo.png"), png(48))
    regle(str(d), format=3, build={"name": "pilote32", "bits": "32", "icon": "logo.png", "version": {"number": "2.1"}}, run={"program": "banc\\hote"})
    code, out = filaire(deux, "build", windows(str(d)))
    assert code == 1 and f"Ce poste n'a pas de compilateur 32 bits. Dépliez l'archive d'un MinGW-w64 « i686 » dans {windows(str(ailleurs))} : Filaire l'y trouvera." in out, out[-2000:]

    etroit = deplie("mingw32")
    (d / "banc").mkdir()
    ecrit(str(tmp_path / "hote.cpp"), HOTE.replace("pilote64", "pilote32"))
    r = subprocess.run(["i686-w64-mingw32-g++-posix", "-static", "-Wall", "-Wextra", "-Werror", str(tmp_path / "hote.cpp"), "-o", str(d / "banc" / "hote.exe"), "-lversion"], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:3000]
    # Un Windows sans la moitié 32 bits de Wine (wine32) ne lance pas ce programme cible : la DLL se compile, sans s'essayer.
    lance = os.path.isdir(os.path.join(env["WINEPREFIX"], "drive_c", "windows", "syswow64"))
    code, out = filaire(deux, "run" if lance else "build", windows(str(d)))
    assert code == 0 and "Compilation avec g++ " in out and ", 32 bits" in out and "Attention" not in out, out[-3000:]
    assert f"{etroit} -msse2 -mfpmath=sse " in out and " -F pe-i386 gen/ressources.rc obj/release-dll-32/ressources.o" in out, out[-3000:]
    octets = (d / "build" / "bin" / "pilote32.dll").read_bytes()
    pe = int.from_bytes(octets[0x3C:0x40], "little")
    assert octets[pe + 4:pe + 6] == b"\x4c\x01"                                          # 0x14C : un processeur x86, en 32 bits
    assert "pilote32.dll.lib /machine:x86" in (d / "build" / "bin" / "DemoBibliotheque.h").read_text(encoding="utf-8")
    if lance:
        assert {f"chargée de {windows(str(d))}\\build\\bin\\pilote32.dll", "I = 1.50 V", "icône oui", "FileVersion = 2.1"} <= set(out.splitlines()), out[-3000:]
        # En 64 bits, il ne la chargerait pas ; la DLL 32 bits, elle, est restée compilée.
        assert "Le programme cible est en 32 bits, et « pilote32.dll » en 64 bits" in filaire(deux, "run", windows(str(d)), "--bits", "64")[1]
        assert "seule l'édition de liens est refaite" in filaire(deux, "build", windows(str(d)))[1]
    code, out = filaire(deux, "clean", windows(str(d)))
    assert code == 0 and "Gardé" not in out and not (d / "build").exists(), out


# Une fonction __stdcall d'une DLL 32 bits a trois noms possibles : le sien, celui que lui donne Visual Studio, celui de MinGW.
CONVENTIONS = """
int __stdcall ecart(int a, int b);
int __stdcall ecart_msvc(int a, double b);
int __stdcall ecart_mingw(int a, int b);
"""
EXPORTS = {64: ("ecart", "ecart_msvc", "ecart_mingw"), 32: ("ecart = ecart@8", "_ecart_msvc@12 = ecart_msvc@12", "ecart_mingw@8")}


@pytest.mark.parametrize("bits", [64, 32])
def test_une_dll_appelee(tmp_path, prefixe, bits):
    """Un programme de Windows appelle la DLL de tests/test_dll.py, compilée pour lui, en 64 et en 32 bits : les mêmes résultats que
    sous Linux — nombres, tableaux, chaînes, struct rendue ou passée par adresse, adresses. Une fonction __stdcall se trouve sous
    chacun de ses noms. Une DLL de l'autre architecture se dit."""
    cible = {64: "x86_64", 32: "i686"}
    if not shutil.which("i686-w64-mingw32-g++-posix") or bits == 32 and not os.path.isdir(os.path.join(prefixe["WINEPREFIX"], "drive_c", "windows", "syswow64")):
        pytest.skip("il faut g++-mingw-w64-i686-posix, et wine32 pour l'essai en 32 bits")
    dll = tmp_path / "mesure"
    dll.mkdir()
    ecrit(str(dll / "conventions.c"), "".join(ligne.replace(";", " { return a - (int)b; }\n") for ligne in CONVENTIONS.splitlines()))
    for n, noms in EXPORTS.items():
        ecrit(str(dll / f"{n}.def"), "EXPORTS\n" + "".join(f"  {nom}\n" for nom in noms))
        subprocess.run([f"{cible[n]}-w64-mingw32-gcc-posix", "-shared", "-static", "-O1", "-o", str(dll / f"{n}.dll"), os.path.join(DLL_ESSAI, "mesure.c"),
                        str(dll / "conventions.c"), str(dll / f"{n}.def")], check=True, timeout=300)

    p, fonctions, attendu = appels_d_une_dll()
    noms = ["ecart", "ecart_msvc", "ecart_mingw"]
    for i, nom in enumerate(noms):
        p.sortie(nom, (p.bloc(f"dll.mesure.{nom}", a=50 + i, b=8.0 if nom == "ecart_msvc" else 8), "result"))
    d = projet_a_dll(tmp_path, p, str(dll / f"{bits}.dll"), fonctions + noms, extra=CONVENTIONS)
    genere(d, "--bits", str(bits))
    exe = croise(d, (GXX,) if bits == 64 else ("i686-w64-mingw32-g++-posix", "-msse2", "-mfpmath=sse"))
    shutil.copy(dll / f"{bits}.dll", os.path.join(os.path.dirname(exe), "mesure.dll"))
    code, sortie, erreurs = wine(prefixe, exe)
    assert code == 0, (sortie, erreurs)
    assert valeurs_affichees(sortie.splitlines()) == {**attendu, "ecart": "42", "ecart_msvc": "43", "ecart_mingw": "44"}

    shutil.copy(dll / f"{96 - bits}.dll", os.path.join(os.path.dirname(exe), "mesure.dll"))
    code, sortie, erreurs = wine(prefixe, exe)
    assert code == 1 and "« mesure » (mesure.dll) ne se charge pas : elle n'est pas faite pour ce programme" in erreurs, (code, sortie, erreurs)


def dit(entrees):
    """Ce que la console de l'éditeur a reçu : le texte de ses entrées, ligne par ligne."""
    return "".join(e["t"] if e["t"].endswith("\n") else e["t"] + "\n" for e in entrees).replace("\r\n", "\n").splitlines()


def test_l_editeur(tmp_path, outil):
    """L'éditeur servi par l'outil de Windows. F5 compile et exécute le projet ; « Exécuter ce VI » lance le VI seul avec
    sa face-avant — « --filaire-face », que la 0.59 et la 0.60 faisaient refuser par le programme : l'outil relaie son
    état, ses réglages, et l'arrête. Un programme à IHM, lancé par F5, attend sa fenêtre et finit avec elle."""
    for exemple in ("Demo", "DemoGraphes"):
        shutil.copytree(os.path.join(ROOT, "examples", exemple), tmp_path / exemple)
    compteur(tmp_path)
    with ServeurWindows(outil, str(tmp_path)) as srv:
        code, etat = srv.get("/api/state")
        assert code == 200 and any(t["id"] == "gcc" for t in etat["toolchains"]), etat.get("toolchains")
        # F5.
        code, res = srv.post("/api/build", {"project": "Demo", "run": True})
        assert code == 200 and res.get("job"), res
        job, sortie = srv.wait_job(timeout=300)
        lignes = dit(sortie)
        assert job["ok"] and ["Moyenne = 9.75", "en dessous du seuil", "moyenne = 9.75"] == [x for x in lignes if "oyenne" in x or "seuil" in x][-3:], lignes[-8:]
        # « Exécuter ce VI » : un VI qui ne fait qu'un calcul, puis un VI qui tourne.
        code, res = srv.post("/api/face/run", {"project": "DemoGraphes", "vi": "Main", "values": {"v1": 250}})
        assert code == 200 and res.get("job"), res
        valeurs, st = attend_etat(srv, lambda s, v: s.get("done") is True, delai=300)
        job, sortie = srv.wait_job(timeout=120)
        lignes = dit(sortie)
        assert st["code"] == 0 and abs(valeurs["v5"] - 250) < 0.5 and job["ok"], (st["code"], valeurs.get("v5"), lignes[-6:])
        assert any("Exécution de face_Main.exe --filaire-face=build/face/face_Main" in x for x in lignes) and not any("argument inconnu" in x for x in lignes), lignes[-6:]
        code, res = srv.post("/api/face/run", {"project": "DemoGraphes", "vi": "Oscilloscope", "values": {}, "traced": {"v6": 64}})
        assert code == 200 and res.get("job"), res
        valeurs, st = attend_etat(srv, lambda s, v: v.get("v8", 0) >= 3, delai=300)
        assert st["done"] is False and valeurs["v1"] == 50
        assert srv.post("/api/face/set", {"id": "v1", "value": 75})[1]["ok"] is True
        valeurs, st = attend_etat(srv, lambda s, v: v.get("v1") == 75)
        assert srv.post("/api/face/set", {"id": "v4", "value": True})[1]["ok"] is True               # « arrêter »
        valeurs, st = attend_etat(srv, lambda s, v: s.get("done") is True)
        job, sortie = srv.wait_job(timeout=60)
        assert st["code"] == 0 and job["ok"] and any(re.fullmatch(r"tours = \d+", x) for x in dit(sortie))
        # « Arrêter » : le programme qui tourne est arrêté.
        code, res = srv.post("/api/face/run", {"project": "DemoGraphes", "vi": "Oscilloscope", "values": {}})
        attend_etat(srv, lambda s, v: v.get("v8", 0) >= 2, delai=120)
        assert srv.post("/api/job/stop", {})[0] == 200
        job, sortie = srv.wait_job(timeout=60)
        assert not job["running"] and any("Programme arrêté" in x for x in dit(sortie))
        attend_etat(srv, lambda s, v: s.get("waiting") is True and s["active"] is False)
        # Un programme à IHM : F5 le compile sans console et le lance ; il dit son adresse, attend sa page, finit avec elle.
        code, res = srv.post("/api/build", {"project": "Compteur", "run": True})
        assert code == 200 and res.get("job"), res
        adresse, entrees, since, limite = None, [], 0, time.time() + 300
        while adresse is None and time.time() < limite:
            _, st = srv.get(f"/api/job?since={since}")
            entrees += st["entries"]
            since = st["next"]
            for e in entrees:
                m = re.search(r"IHM : (http://127\.0\.0\.1:\d+/\?t=[0-9a-f]{32})", e["t"])
                if m:
                    adresse = m.group(1)
            assert st["running"] or adresse, [e["t"] for e in entrees[-6:]]
            time.sleep(0.05)
        assert adresse and any(" -mwindows" in e["t"] and "-o bin/Compteur.exe" in e["t"] for e in entrees), [e["t"] for e in entrees[-6:]]
        assert sous_systeme(str(tmp_path / "Compteur" / "build" / "bin" / "Compteur.exe")) == 2
        page = Programme.__new__(Programme)
        page.erreurs, page.version, page.valeurs, page.dernier = [], 0, {}, {}
        page.adresse(adresse)
        assert page.demande("POST", "/hello", {"page": "p1"}) == (200, OUI)
        page.attend(lambda q: q.valeurs.get("tours", 0) >= 3)
        assert page.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
        job, sortie = srv.wait_job(timeout=60)
        assert job["ok"] and any(re.fullmatch(r"tours = \d+", x) for x in dit(entrees + sortie)), dit(sortie)[-6:]


DOSSIERS_DE_L_UTILISATEUR = "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\User Shell Folders"


def test_le_navigateur_de_fichiers(tmp_path, outil):
    """Le navigateur de fichiers de l'éditeur, servi par l'outil de Windows : ses emplacements — le Bureau, les Documents et
    les Téléchargements que nomme le registre, les lecteurs —, des chemins à barres obliques inverses, des noms accentués à
    l'aller comme au retour, la date d'un fichier, « Nouveau dossier » et les noms que Windows refuse. Et le Bureau rangé
    dans OneDrive, comme sur le PC de l'utilisateur : le registre le dit par « %USERPROFILE%\\OneDrive\\Bureau », valeur
    à développer que l'outil doit lire telle quelle ; tant que ce dossier n'existe pas, le Bureau d'usage reste proposé."""
    ws = tmp_path / "ws"
    (ws / "Mesures été").mkdir(parents=True)
    (ws / "Mesures été" / "relevé.csv").write_text("1;2;3\n", encoding="utf-8")
    (ws / ".caché").write_text("x", encoding="utf-8")
    ici = windows(str(ws))
    with ServeurWindows(outil, str(ws)) as srv:
        def lister(chemin, **plus):
            code, res = srv.get("/api/fs/list?" + urllib.parse.urlencode({"path": chemin, **plus}))
            assert code == 200, (code, res)
            return res

        def lieux():
            code, res = srv.get("/api/fs/places")
            assert code == 200 and res["ok"] is True and res["sep"] == "\\", res
            return [(x["id"], x["path"]) for x in res["places"]]

        trouves = lieux()
        maison = dict(trouves)["home"]
        assert re.fullmatch(r"C:\\users\\[^\\]+", maison), maison
        assert trouves[:5] == [("workspace", ici), ("home", maison), ("desktop", maison + "\\Desktop"), ("documents", maison + "\\Documents"),
                               ("downloads", maison + "\\Downloads")], trouves
        assert {i for i, _ in trouves[5:]} == {"root"} and {"C:\\", "Z:\\"} <= {c for _, c in trouves[5:]}, trouves
        for _, chemin in trouves:
            assert lister(chemin)["ok"] is True, chemin

        # Le workspace : ses noms accentués, son fichier caché, le dossier qui le contient.
        vu = lister(ici, hidden=1)
        assert (vu["path"], vu["parent"], vu["isWorkspace"], vu["home"]) == (ici, windows(str(tmp_path)), True, maison), vu
        assert [x["name"] for x in vu["dirs"]] == ["Mesures été"] and [(x["name"], x["size"], x.get("hidden")) for x in vu["files"]] == [(".caché", 1, True)]
        assert {"C:\\", "Z:\\"} <= set(vu["roots"])
        assert lister(ici)["files"] == []
        # Le chemin d'un fichier : son dossier, et lui ; sa taille, sa date.
        vu = lister(ici + "\\Mesures été\\relevé.csv")
        assert (vu["path"], vu["file"], vu["parent"]) == (ici + "\\Mesures été", "relevé.csv", ici), vu
        assert [(x["name"], x["size"]) for x in vu["files"]] == [("relevé.csv", 6)]
        assert abs(vu["files"][0]["mtime"] - os.path.getmtime(ws / "Mesures été" / "relevé.csv")) < 2, vu["files"]
        # Un lecteur : rien au-dessus de sa racine. Les barres obliques se lisent aussi ; un lecteur sans barre n'est pas un
        # chemin complet (l'éditeur l'ajoute : typedPath, tests/chemins.test.mjs).
        vu = lister("C:\\")
        assert (vu["path"], vu["parent"]) == ("C:\\", "") and {"users", "windows"} <= {x["name"] for x in vu["dirs"]}, vu
        assert lister("c:/users/")["path"] == "c:\\users"
        assert lister("C:") == {"ok": False, "error": "Indiquez le chemin complet du dossier."}
        assert lister("C:\\absent") == {"ok": False, "error": "Dossier introuvable : C:\\absent"}

        # « Nouveau dossier », et ce que Windows refuse comme nom.
        assert srv.post("/api/fs/mkdir", {"path": ici, "name": "Relevés d'été"}) == (200, {"ok": True, "path": ici + "\\Relevés d'été", "name": "Relevés d'été"})
        assert (ws / "Relevés d'été").is_dir()
        assert srv.post("/api/fs/mkdir", {"path": ici, "name": "Relevés d'été"}) == (200, {"ok": False, "error": "« Relevés d'été » existe déjà dans ce dossier."})
        for nom, pourquoi in (("CON", "ce nom est réservé par Windows"), ("nul.txt", "ce nom est réservé par Windows"), ("fin.", "le nom ne doit pas finir par un point"),
                              ("a:b", 'caractères interdits dans un nom : < > : " / \\ | ? *')):
            assert srv.post("/api/fs/mkdir", {"path": ici, "name": nom}) == (200, {"ok": False, "error": f"Nom de dossier refusé : {pourquoi}."}), nom
        assert sorted(os.listdir(ws)) == [".caché", "Mesures été", "Relevés d'été"]

        # Le Bureau dans OneDrive.
        def registre(valeur):
            code, out, err = wine(outil[1], "reg", "add", DOSSIERS_DE_L_UTILISATEUR, "/v", "Desktop", "/t", "REG_EXPAND_SZ", "/d", valeur, "/f")
            assert code == 0, (out, err)

        registre("%USERPROFILE%\\OneDrive\\Bureau")
        try:
            assert dict(lieux())["desktop"] == maison + "\\Desktop"       # le dossier que dit le registre n'existe pas encore
            assert srv.post("/api/fs/mkdir", {"path": maison, "name": "OneDrive"})[1]["ok"] is True
            assert srv.post("/api/fs/mkdir", {"path": maison + "\\OneDrive", "name": "Bureau"})[1]["ok"] is True
            trouves = lieux()
            assert trouves[2:5] == [("desktop", maison + "\\OneDrive\\Bureau"), ("documents", maison + "\\Documents"), ("downloads", maison + "\\Downloads")], trouves
            assert lister(maison + "\\OneDrive\\Bureau")["parent"] == maison + "\\OneDrive"
        finally:
            registre("%USERPROFILE%\\Desktop")
        assert dict(lieux())["desktop"] == maison + "\\Desktop"


# --- déboguer ----------------------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def banc_debogage(tmp_path_factory):
    """Le banc de tests/test_debogage_transport.py, compilé pour Windows : sans un avertissement."""
    exe = str(tmp_path_factory.mktemp("banc_debogage") / "banc.exe")
    r = subprocess.run([GXX, "-std=c++17", "-O1", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror", "-I", RESOURCES, "-static", "-o", exe,
                        BANC_DEBOGAGE, TRANSPORT_DEBOGAGE, LIAISON, "-lws2_32"], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:3000]
    return exe


def test_le_programme_debogue(tmp_path, prefixe, banc_debogage):
    """Ce qu'un programme compilé avec « Débogage » (après la 0.62) fait de propre à Windows : le dossier de l'exécution, au
    nom accentué, reçu par l'environnement, dont un programme qu'il lance n'hérite pas ; ses liaisons par Winsock ; ses
    tâches arrêtées ensemble ; ses dernières valeurs écrites en finissant ; et, lancé à la main, rien de tout cela."""
    lances = []

    def lance_banc(*args, **options):
        d = tmp_path / f"exécution {len(lances)}"
        lances.append(ProgrammeDebogue(WINE, d, banc_debogage, *args, env={**prefixe, "FILAIRE_DEBUG": windows(str(d))}, **options))
        return lances[-1]

    try:
        p = lance_banc("sequence", marques=[("B", "Séquence", "n2")])
        assert p.ou() == [("Séquence", "n2")] and p.dit() == ["bloc n1"]
        assert p.pas("into") == [("Séquence", "n2"), ("Moyenne", "n1")]
        assert p.pas("out") == [("Séquence", "n3")]
        assert p.valeur("Séquence", "n2.out")["got"] == {"n": 1, "turn": p.valeur("Séquence", "n1.out")["got"]["turn"], "v": 4}
        assert p.fais("continue") == {"ok": True}
        code, fin = p.fin()
        assert code == 0 and {k: v.get("v") for k, v in fin["vis"]["Séquence"].items()} == {"n1.out": 3, "n2.out": 4, "n3:i": 2, "n4.out": 4, "n3.total": 5}
        p = lance_banc("taches", marques=[("B", "Tâches", "n2")])
        st = p.attend()
        while not all(t["stopped"] for t in st["threads"] if t.get("from")):      # l'autre tâche finit d'abord son bloc
            st = p.attend()
        assert len(st["threads"]) >= 2 and p.ou(st)[-1] == ("Tâches", "n2")
        p.marque([])
        assert p.fais("continue") == {"ok": True}
        assert p.fin()[0] == 0 and p.dit() == ["tâches finies", "fini"]
        p = lance_banc("enfant")
        assert p.fin()[0] == 0 and "FILAIRE_DEBUG=(absente)" in p.dit()
    finally:
        for p in lances:
            p.ferme()
    seul = tmp_path / "seul"
    seul.mkdir()
    code, out, err = wine(prefixe, banc_debogage, "sequence", cwd=seul)
    assert (code, out.splitlines()[-1], err, os.listdir(seul)) == (0, "fini", "", [])


def test_deboguer(tmp_path, outil):
    """Déboguer sur le diagramme (après la 0.62), avec l'outil de Windows : ce que l'éditeur lui demande, jusqu'au programme.
    Le workspace a un nom accentué, que le programme reçoit par son environnement. Un point d'arrêt dans une boucle, une
    sonde, le sous-VI où l'on entre et d'où l'on sort, les dernières valeurs quand il a fini ; puis un programme qui ne finit
    pas : un point d'arrêt posé en route l'arrête, « Arrêter » le termine, et ses dernières valeurs restent."""
    ws = tmp_path / "débogage d'été"
    banc_du_debogage(ws)
    sans_fin(ws)
    with ServeurWindows(outil, str(ws)) as srv:
        dbg = Debogueur(srv, "Banc")
        dbg.reperes([{"vi": "Main", "node": "n4"}], [{"vi": "Main", "wire": "n4.out"}])
        dbg.lance()
        assert dbg.ou(dbg.attend("paused", 300)) == [("Main", "n4")]
        assert dbg.fais("continue")["ok"] and dbg.ou() == [("Main", "n4")]
        assert [dbg.valeur("Main", w)["v"] for w in ("n2:i", "n3.v2", "n2:t1", "n4.out")] == [1, 2, 0, 0]
        assert dbg.pas("over") == [("Main", "n5")] and dbg.pas("over") == [("Main", "n3")]
        assert dbg.pas("into") == [("Main", "n3"), ("Doubler", "n2")]
        assert dbg.pas("out") == [("Main", "n4")]
        st = dbg.appelle("GET", "/api/debug/state?since=")
        assert [(p["vi"], p["wire"], p["got"].get("v")) for p in st["probes"]] == [("Main", "n4.out", 2)]
        dbg.reperes()
        assert dbg.fais("continue")["ok"]
        fin = dbg.attend("done")
        etat, sortie = srv.wait_job(180)
        assert etat["exitCode"] == 0 and "".join(e["t"] for e in sortie if e["k"] == "out").split() == SORTIE_DU_BANC, sortie
        assert (fin["vis"]["Main"]["n4.out"]["n"], fin["vis"]["Main"]["n4.out"]["v"]) == (3, 6)
        dbg = Debogueur(srv, "SansFin")
        dbg.lance()
        dbg.attend("running", 300)
        dbg.reperes([{"vi": "Main", "node": "n2wa"}])
        st = dbg.attend("paused")
        assert st["why"] == "break" and dbg.ou(st)[-1] == ("Main", "n2wa")
        compte = dbg.valeur("Main", "n2w:i")["v"]
        assert srv.post("/api/job/stop", {})[0] == 200
        fin = dbg.attend("done")
        assert fin["over"] and fin["vis"]["Main"]["n2w:i"]["v"] >= compte


HOTE_DE_LIB = r"""// Un programme cible : il charge la DLL, l'appelle trois fois, puis la rend. Un argument de plus : il se lance d'abord une fois.
#include <windows.h>
#include <process.h>
#include <cstdint>
#include <cstdio>
#include <string>
int main()
{
    int argc = 0;
    wchar_t** argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (argc > 2) {
        wchar_t moi[1024];
        GetModuleFileNameW(nullptr, moi, 1024);
        const std::wstring chemin = L"\"" + std::wstring(argv[1]) + L"\"";
        if (_wspawnl(_P_WAIT, moi, L"hote", chemin.c_str(), nullptr) != 0) return 5;
    }
    const HMODULE dll = LoadLibraryW(argv[1]);
    const auto doubler = dll ? reinterpret_cast<int32_t (*)(int32_t, int32_t*)>(reinterpret_cast<void*>(GetProcAddress(dll, "Lib_Doubler"))) : nullptr;
    int32_t y = 0;
    for (int32_t k = 1; k <= 3; ++k) {
        if (!doubler || doubler(k, &y) != 0) return 1;
        std::printf("%d\n", static_cast<int>(y));
        std::fflush(stdout);
    }
    return FreeLibrary(dll) ? 0 : 6;
}
"""


def test_deboguer_une_dll(tmp_path, outil):
    """F5 dans une bibliothèque, avec l'outil de Windows : la DLL est compilée, son programme cible lancé, et chacun de ses
    appels s'arrête dans le VI. Il se lance d'abord une seconde fois : des deux programmes qui chargent la DLL, le premier à
    l'appeler est débogué, l'autre va jusqu'au bout sans attendre. Il rend la DLL avant de finir ; il finit bien."""
    ws = tmp_path / "débogage d'été"
    ws.mkdir()
    d = bibliotheque_a_deboguer(ws, {"Doubler": doubler()}, ["Doubler"])
    os.makedirs(os.path.join(d, "banc"))
    ecrit(str(tmp_path / "hote.cpp"), HOTE_DE_LIB)
    r = subprocess.run([GXX, "-static", "-Wall", "-Wextra", "-Werror", str(tmp_path / "hote.cpp"), "-o", os.path.join(d, "banc", "hote.exe")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:3000]
    regle(d, run={"program": "banc\\hote", "args": '"%FILAIRE_SORTIE%" deux'})
    with ServeurWindows(outil, str(ws)) as srv:
        dbg = Debogueur(srv, "Lib")
        dbg.reperes([{"vi": "Doubler", "node": "n4"}])
        dbg.lance()
        dbg.attend("paused", 300)
        for k in (1, 2, 3):
            assert dbg.ou() == [("Doubler", "n4")] and (dbg.valeur("Doubler", "n1.out")["v"], dbg.valeur("Doubler", "n2.out")["v"]) == (k, 2 * k)
            assert dbg.fais("continue")["ok"]
        fin = dbg.attend("done")
        etat, sortie = srv.wait_job(180)
        assert etat["exitCode"] == 0 and "".join(e["t"] for e in sortie if e["k"] == "out").split() == ["2", "4", "6"] * 2, sortie
        assert list(fin["vis"]) == ["Doubler"] and fin["vis"]["Doubler"]["n2.out"]["v"] == 6


TIENT = r"""// Tient un fichier ou un dossier ouvert un moment, comme un antivirus qui le lit : Windows refuse de le remplacer, de l'effacer.
#include <windows.h>
#include <cstdio>
int main()
{
    int argc = 0;
    wchar_t** argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    const HANDLE tenu = CreateFileW(argv[1], GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, nullptr);
    if (tenu == INVALID_HANDLE_VALUE) return 1;
    std::puts("tenu");
    std::fflush(stdout);
    Sleep(static_cast<DWORD>(_wtoi(argv[2])));
    return CloseHandle(tenu) ? 0 : 2;
}
"""


def test_un_fichier_tenu_un_instant(tmp_path, outil):
    """Un antivirus lit un fichier à peine écrit, et Windows refuse alors de le remplacer ou de l'effacer (vu le 31 décembre 2026 sur le
    PC de l'utilisateur : un workspace neuf qui ne se remplissait pas, « impossible de remplacer … »). L'outil insiste. Tenu plus
    longtemps, il le dit, ne perd pas l'ancien fichier, et ne laisse rien à côté. De même pour le dossier d'une exécution à déboguer,
    et pour un programme que l'on recompile : l'éditeur de liens échouait (vu là aussi)."""
    ws = tmp_path / "ws"
    d = banc_du_debogage(ws)
    exe = str(tmp_path / "tient.exe")
    ecrit(str(tmp_path / "tient.cpp"), TIENT)
    r = subprocess.run([GXX, "-static", "-Wall", "-Wextra", "-Werror", str(tmp_path / "tient.cpp"), "-o", exe], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:3000]

    def tient(chemin, ms):
        p = subprocess.Popen([WINE, exe, windows(chemin), str(ms)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=outil[1])
        assert p.stdout.readline().strip() == b"tenu"
        return p
    main = os.path.join(d, "Main.vi.json")
    with ServeurWindows(outil, str(ws)) as srv:
        _, vi = srv.get("/api/vi?project=Banc&vi=Main")
        for ms, attendu in ((600, 200), (6000, 400)):
            vi["description"] = f"tenu {ms}"
            p = tient(main, ms)
            code, res = srv.post("/api/vi/save", {"project": "Banc", "vi": "Main", "data": vi})
            assert code == attendu, (ms, code, res)
            assert attendu == 200 or re.search(r"impossible de remplacer « .* » \(erreur \d+ du système\)", res["error"]), res
            assert p.poll() is None or attendu == 200
            p.wait()
            with open(main, encoding="utf-8") as f:
                assert json.load(f)["description"] == "tenu 600"
            assert sorted(os.listdir(d)) == ["Doubler.vi.json", "Main.vi.json", "project.json", "types.json"], os.listdir(d)
        # Ce qu'une exécution débogée a laissé : la suivante l'efface d'abord.
        dbg = Debogueur(srv, "Banc")
        for ms in (0, 600, 6000):
            dbg.reperes([{"vi": "Main", "node": "n4"}])
            p = tient(os.path.join(d, "build", "debug", "Banc", "pris"), ms) if ms else None
            code, res = srv.post("/api/build", {"project": "Banc", "run": True, "debug": True})
            if ms == 6000:
                assert code == 500 and "un autre programme le tient" in res["error"], res
                p.wait()
                continue
            assert code == 200 and dbg.ou(dbg.attend("paused", 300)) == [("Main", "n4")]
            dbg.reperes()
            assert dbg.fais("continue")["ok"] and dbg.attend("done")["over"]
            srv.wait_job(180)
        # Le programme lui-même, que l'on recompile aussitôt : l'éditeur de liens, lui, n'attend pas. Les objets des deux façons de
        # compiler sont là d'abord : il commence tout de suite.
        programme = os.path.join(d, "build", "bin", "Banc.exe")
        for ms, debogue in ((0, False), (1200, True), (6000, False)):
            p = tient(programme, ms) if ms else None
            assert srv.post("/api/build", {"project": "Banc", "run": False, "debug": debogue})[0] == 200
            etat, entrees = srv.wait_job(180)
            dit = [e["t"] for e in entrees if "« Banc.exe » est tenu par un autre programme" in e["t"]]
            assert len(dit) == (ms == 6000), entrees
            assert etat["exitCode"] == 0 or ms == 6000, entrees         # le g++ de Linux qui sert ici, lui, remplace même un fichier tenu
            if p:
                p.wait()


def test_ce_que_windows_cache(tmp_path, outil):
    """Les attributs « caché » et « système » d'un fichier ou d'un dossier de Windows, que l'explorateur ne montre pas : le
    navigateur de fichiers les laisse de côté, et les marque quand on demande à tout voir. Wine garde ces attributs à côté
    du fichier (attributs étendus) : l'essai est sauté là où le disque n'en veut pas."""
    ws = tmp_path / "ws"
    (ws / "Sauvegardes").mkdir(parents=True)
    for nom in ("visible.txt", "discret.txt", "desktop.ini"):
        (ws / nom).write_text("x", encoding="utf-8")
    ici = windows(str(ws))
    for nom, attribut in (("discret.txt", "+h"), ("desktop.ini", "+s"), ("Sauvegardes", "+h")):
        code, out, err = wine(outil[1], "attrib", attribut, ici + "\\" + nom)
        assert code == 0, (nom, out, err)
    code, out, err = wine(outil[1], "attrib", ici + "\\discret.txt")
    if code != 0 or "H" not in out.split("Z:")[0]:
        pytest.skip("Wine ne garde pas l'attribut « caché » sur ce disque (pas d'attributs étendus)")
    with ServeurWindows(outil, str(ws)) as srv:
        def lister(**plus):
            code, res = srv.get("/api/fs/list?" + urllib.parse.urlencode({"path": ici, **plus}))
            assert code == 200 and res["ok"] is True, (code, res)
            return [(x["name"], x.get("hidden", False)) for x in res["dirs"]], [(x["name"], x.get("hidden", False)) for x in res["files"]]

        assert lister() == ([], [("visible.txt", False)])
        assert lister(hidden=1) == ([("Sauvegardes", True)], [("desktop.ini", True), ("discret.txt", True), ("visible.txt", False)])


# --- les interfaces de Windows -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("bloc, broches", [("sound.devices", ("inputs", "outputs")), ("video.cameras", ("names", "ids"))])
def test_un_programme_demande_ses_peripheriques_a_windows(tmp_path, prefixe, bloc, broches):
    """Lister les périphériques du son (WASAPI), les caméras (Media Foundation) : le programme parle à Windows par des interfaces
    COM. Compilé à -O2, il s'arrêtait à leur premier appel jusqu'au 30 décembre 2026 (tests/test_fenetre.py). Ce Windows n'a ni
    carte son ni caméra : les listes sont vides, et le programme va au bout."""
    d = projet(tmp_path, {"Main": ([node("n1", bloc, 40, 40), show("n2", 300, 40), show("n3", 300, 120)], [wire(1, ("n1", broches[0]), ("n2", "x")), wire(2, ("n1", broches[1]), ("n3", "x"))], [])})
    genere(d)
    code, out, err = wine(prefixe, croise(d), cwd=d)
    assert (code, out) == (0, "[]\n[]\n"), (code, out, err[-2000:])
    assert [x for x in err.splitlines() if not x.startswith("ALSA lib ")] == []        # Wine cherche la carte son par la bibliothèque de Linux, qui se plaint


# --- la face-avant d'un VI exécuté seul --------------------------------------------------------------------------------------

@a_l_ecran
def test_les_fichiers_d_une_ihm(tmp_path, prefixe, ecran):  # noqa: F811
    """Ce que montre un explorateur de fichiers posé sur une IHM, et la boîte qu'ouvre le petit dossier d'un champ (disk_transport.cpp),
    contre le code de Wine : ses recherches, ses dossiers de l'utilisateur, sa boîte des fichiers, par COM, menée au clavier. Le banc
    est celui de tests/test_disk_transport.py."""
    runtime = os.path.join(ROOT, "resources")
    sources = [os.path.join(ROOT, "tests", "banc_disque.cpp"), *(os.path.join(runtime, f + "_transport.cpp") for f in ("disk", "panel", "link", "ihm"))]
    objet = lambda source: str(tmp_path / (os.path.basename(source)[:-4] + ".o"))  # noqa: E731
    exe = str(tmp_path / "banc.exe")
    with ThreadPoolExecutor(4) as fils:
        faits = list(fils.map(lambda s: subprocess.run([GXX, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-I", runtime, "-c", s, "-o", objet(s)], capture_output=True, text=True, timeout=600), sources))
    faits.append(subprocess.run([GXX, "-static", "-o", exe, *map(objet, sources), "-lws2_32", "-lgdi32", "-ldwmapi", "-lole32"], capture_output=True, text=True, timeout=600))
    assert [r.stderr[:2000] for r in faits] == [""] * len(faits)

    ici = tmp_path / "ici"
    fond = ici / ("l" * 200) / ("l" * 200)                                                   # plus de 260 caractères
    for dossier in (ici / "Mesures" / "archives", fond):
        dossier.mkdir(parents=True)
    for chemin, taille in (("Mesures/essai 10.csv", 30), ("Mesures/Essai 2.csv", 20), ("Mesures/notes.txt", 7), ("Mesures/.secret", 5), (fond / "au fond.txt", 3)):
        (ici / chemin).write_bytes(b"x" * taille)
        os.utime(ici / chemin, (1798466700, 1798466700 + taille))

    def demande(*lignes):
        code, sortie, erreurs = wine(prefixe, exe, cwd=ici, entree="".join("\t".join(x) + "\n" for x in lignes))
        assert code == 0, erreurs
        return [json.loads(x) for x in sortie.splitlines()]

    racine = windows(str(ici))
    lu, encore, profond, ordinateur, absent, ou, places = demande(("liste", "Mesures"), ("liste", racine + "\\Mesures\\notes.txt"), ("liste", windows(str(fond))), ("liste", ""), ("liste", "C:\\rien"), ("ici",), ("places",))
    assert (lu["error"], lu["path"], lu["parent"]) == ("", racine + "\\Mesures", racine)
    assert lu["entries"][0][:3] == ["archives", True, 0] and lu["entries"][1:] == [["Essai 2.csv", False, 20, 1798466720], ["essai 10.csv", False, 30, 1798466730], ["notes.txt", False, 7, 1798466707]]
    assert encore == dict(lu, file="notes.txt", stamp=encore["stamp"])
    assert (profond["error"], profond["path"], [x[0] for x in profond["entries"]]) == ("", windows(str(fond)), ["au fond.txt"])
    assert ordinateur["top"] is True and {"C:", "Z:"} <= {x[0] for x in ordinateur["entries"]}
    assert absent["error"] == "Dossier introuvable : C:\\rien"
    assert ou == {"here": racine, "sep": "\\", "box": True}
    maison = dict(places)["home"]
    assert maison.startswith("C:\\users\\") and ["desktop", maison + "\\Desktop"] in places and ["root", "Z:\\"] in places, places

    def boite(sorte, titre, fichiers, valeur, *touches):
        """La boîte ouverte, puis menée au clavier jusqu'à ce qu'elle réponde."""
        windows_neuf(prefixe)
        with open(tmp_path / "demande.txt", "w", encoding="utf-8") as f:
            f.write("\t".join(("boite", sorte, titre, fichiers, valeur)) + "\n")
        with open(tmp_path / "demande.txt", encoding="utf-8") as f, open(tmp_path / "reponse.txt", "wb") as g:
            p = subprocess.Popen([WINE, exe], cwd=ici, stdin=f, stdout=g, stderr=subprocess.DEVNULL, env={**prefixe, **ecran})
        assert mene_la_boite(p, titre, touches, dict(os.environ, **ecran)) == 0
        return json.loads((tmp_path / "reponse.txt").read_text(encoding="utf-8"))

    valider, tout, essai = ("key", "Return"), ("key", "ctrl+a"), "Mesures\\Essai 2.csv"
    # Elle s'ouvre sur le fichier que l'on a déjà ; un nom tapé sans extension prend la première de sa sorte.
    assert boite("open", "Choisir un fichier", "Texte|*.txt;*.csv", essai, valider) == [0, racine + "\\Mesures\\Essai 2.csv", ""]
    assert boite("save", "Ranger les mesures", "Mesures|*.csv|Images|*.png", essai, tout, ("type", "neuf"), valider) == [0, racine + "\\Mesures\\neuf.csv", ""]
    assert boite("folder", "Choisir un dossier", "", "Mesures\\archives", valider) == [0, racine + "\\Mesures\\archives", ""]
    assert boite("open", "Choisir un fichier", "", "", ("key", "Escape")) == [1, "", ""]
    assert not (ici / "Mesures" / "neuf.csv").exists()


def test_les_pages_des_cadres_web(tmp_path, prefixe):
    """Ce qui donne leurs pages aux cadres web d'une IHM (frame_transport.cpp), contre le code de Wine : ses chemins, ses lecteurs, sa
    seconde adresse. Un nom que Windows lit autrement — « index.html. », un flux, un lecteur — n'ouvre rien. Le banc est celui de
    tests/test_frame_transport.py."""
    exe = str(tmp_path / "banc.exe")
    sources = [os.path.join(ROOT, "tests", "banc_cadres.cpp"), *(os.path.join(RESSOURCES, f + "_transport.cpp") for f in ("frame", "link"))]
    r = subprocess.run([GXX, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror", "-I", RESSOURCES, "-static", "-o", exe, *sources, "-lws2_32"], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:3000]
    ici = tmp_path / "ici"
    for chemin, octets in (("Mes notes/été.html", b"celle-ci"), ("Mes notes/style.css", b"p {}"), ("index.html", b"l'accueil"), ("../voisin.html", b"au-dessus")):
        (ici / chemin).parent.mkdir(parents=True, exist_ok=True)
        (ici / chemin).write_bytes(octets)
    racine = windows(str(ici))
    with Banc([WINE, exe], ici, env=prefixe) as b:
        assert b("ouvre", "127.0.0.2") is True
        cle = b("lieu", 0, racine)
        page = b("fichier", cle, "Mes notes\\été.html")
        hote = page["url"].split("/~")[0]
        assert re.fullmatch(r"http://127\.0\.0\.2:\d+", hote) and page["url"] == f"{hote}/~{cle}/Mes%20notes/%C3%A9t%C3%A9.html" and page["stamp"].startswith("8-") and not page["error"]
        for chemin in ("Mes notes/été.html", racine + "\\Mes notes\\été.html", racine.replace("\\", "/") + "/Mes notes/./été.html", "file:///" + urllib.parse.quote(racine.replace("\\", "/") + "/Mes notes/été.html")):
            assert b("fichier", cle, chemin) == page, chemin
        assert lit(page["url"])[::2] == (200, b"celle-ci") and lit(f"{hote}/~{cle}/Mes%20notes/style.css")[::2] == (200, b"p {}") and lit(f"{hote}/~{cle}/")[::2] == (200, b"l'accueil")
        haut = b("fichier", cle, "..\\voisin.html")
        assert not haut["url"].startswith(f"{hote}/~{cle}/") and lit(haut["url"])[::2] == (200, b"au-dessus")
        for reste in ("../voisin.html", "..%5Cvoisin.html", "Mes%20notes%5Cstyle.css", "index.html.", "index.html%20", "index.html::$DATA", "C:/windows/win.ini", "Mes%20notes./style.css", "%5C%5C.%5CC:%5Cwindows%5Cwin.ini"):
            assert lit(f"{hote}/~{cle}/{reste}")[0] == 404, reste
        assert b("fichier", cle, "Mes notes\\absent.html")["error"] == f"« Mes notes\\absent.html » est introuvable dans {racine}."
        assert b("fichier", cle, "Q:\\absent.html")["error"] == "« Q:\\absent.html » est introuvable."
        assert lit(b("texte", cle, "c", "<p>été</p>")["url"])[::2] == (200, "<p>été</p>".encode())
        assert b("ferme") < 1500


def test_face_avant(tmp_path, prefixe, lance):
    """Le VI exécuté depuis sa face-avant, comme l'éditeur le lance : « --filaire-face=<dossier> ». Le programme ne voit
    pas cette option parmi les siennes (la faute de la 0.59 et de la 0.60 sous Windows), écrit son port, répond à qui a le
    jeton, prend les réglages, finit par sa commande, et laisse ses dernières valeurs. Sans l'option : un programme comme
    un autre, avec ses options à lui ; une option inconnue reste refusée."""
    d = projet(tmp_path, {"Main": ([node("p", "console.print", 200, 40), const("c", "string", "été", 40, 40)], [wire(1, ("c", "out"), ("p", "x"))], []), "Boucle": boucle()})
    genere(d, "--face", "Boucle")
    exe = croise(d)
    assert sous_systeme(exe) == 3
    dossier = os.path.join(d, "build", "face", "face_Boucle")
    os.makedirs(dossier)
    with open(os.path.join(dossier, "init.json"), "w", encoding="utf-8") as f:
        json.dump({"token": "abc", "values": {"gain": 4, "pas": 2}, "latched": [], "traced": {"tours": 8}}, f)
    p = lance(exe, "--filaire-face=build/face/face_Boucle", cwd=d)
    limite = time.time() + 30
    while time.time() < limite and not os.path.exists(os.path.join(dossier, "port")):
        assert p.p.poll() is None, (p.p.returncode, p.sorties, p.erreurs)        # 0.60.0 : code 2, « argument inconnu : --filaire-face »
        time.sleep(0.02)
    with open(os.path.join(dossier, "port"), encoding="utf-8") as f:
        p.port, p.jeton = int(f.read()), "abc"
    p.attend(lambda q: q.valeurs.get("tours", 0) >= 3)
    assert p.valeurs["gain"] == 4 and p.valeurs["pas"] == 2 and p.valeurs["seuil"] == 1000000
    assert p.brut("GET", "/state?since=0&t=mauvais")[0] == 403 and p.brut("GET", "/state?since=0&t=abc", hote="evil.example")[0] == 403
    assert p.demande("POST", "/set", {"id": "gain", "value": 10})[1]["ok"] is True
    assert p.demande("POST", "/set", {"id": "gain", "value": "x"})[1] == {"ok": False, "error": "un nombre est attendu"}
    p.attend(lambda q: q.valeurs.get("gain") == 10 and q.valeurs.get("produit", 0) >= 100 and q.valeurs["produit"] % 10 == 0)
    trace = p.etat(0)["trails"]["tours"]
    assert len(trace["p"]) <= 16 and trace["p"][1::2] == list(range(trace["at"] + 1, trace["at"] + 1 + len(trace["p"]) // 2))
    assert p.demande("POST", "/set", {"id": "arreter", "value": True})[1]["ok"] is True
    assert p.sortie() == 0
    tours = int(p.sorties[1].split(" = ")[1])
    assert p.sorties == [p.sorties[0], f"tours = {tours}", f"total = {100 + 2 * tours}"] and p.erreurs == []
    with open(os.path.join(dossier, "final.json"), encoding="utf-8") as f:
        final = json.load(f)
    assert final["done"] is True and final["code"] == 0 and final["values"]["tours"] == tours and not os.path.exists(os.path.join(dossier, "port"))
    # Sans face-avant : ses entrées sont des options, les accents passent.
    assert wine(prefixe, exe, "--arreter=true", "--gain=1.5", "--total=7", "--pas=3", cwd=d) == (0, "produit = 0\ntours = 1\ntotal = 10\n", "")
    code, out, err = wine(prefixe, exe, "--inconnue=1", cwd=d)
    assert code == 2 and "argument inconnu : --inconnue" in err, (code, out, err)
    code, out, err = wine(prefixe, exe, "--filaire-face=build/absent", "--arreter=true", cwd=d)
    assert code == 0 and "init.json » ne se lit pas : le programme tourne sans face-avant" in err and "tours = 1" in out
    # Le programme du projet : la console de Windows en UTF-8.
    genere(d)
    assert wine(prefixe, croise(d), cwd=d) == (0, "été\n", "")


# --- le programme à IHM ------------------------------------------------------------------------------------------------------

def test_programme_a_ihm(tmp_path, prefixe, lance):
    """Le programme à IHM : sans console (le sous-système « fenêtre »), il sert sa page, attend qu'elle se présente, vit,
    et finit quand elle s'en va — la commande d'arrêt d'abord, s'il en a une. Sa sortie se lit quand on la lui a donnée."""
    d = compteur(tmp_path)
    genere(d)
    exe = croise(d)
    assert sous_systeme(exe) == 2
    p = lance(exe, "--gain=3", cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    with open(os.path.join(ROOT, "web", "ihm.html"), "rb") as f:
        assert p.brut("GET", "/") == (200, f.read())
    with open(os.path.join(ROOT, "web", "style.css"), "rb") as f:
        assert p.brut("GET", "/style.css") == (200, f.read())
    panel = json.loads(p.brut("GET", "/panel.json")[1].decode("utf-8"))
    assert panel["title"] == "Compteur d'essai" and panel["zone"] == ZONE
    assert p.brut("GET", "/state?since=0")[0] == 403
    time.sleep(0.4)
    assert p.p.poll() is None and p.sorties == []                                     # le diagramme attend la page
    assert p.demande("POST", "/hello", {"page": "p1", "traced": {"tours": 8}, "dialogs": True}) == (200, OUI)
    p.attend(lambda q: q.valeurs.get("tours", 0) >= 3)
    assert p.valeurs["gain"] == 3
    assert p.demande("POST", "/set", {"id": "gain", "value": 10})[1]["ok"] is True
    p.attend(lambda q: q.valeurs.get("gain") == 10 and q.valeurs.get("produit", 0) >= 100)
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0
    tours = int(p.sorties[1].split(" = ")[1])
    assert p.sorties == [p.sorties[0], f"tours = {tours}", f"total = {100 + tours}"] and tours >= 3
    # Personne ne vient : il le dit (sur sa sortie d'erreur, quand on la lit) et rend 3.
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_FIRST_MS="300")
    assert p.sortie() == 3 and any("sa page ne s'est pas présentée" in ligne for ligne in p.erreurs), p.erreurs
    # Sans commande d'arrêt : la fenêtre fermée, le programme s'arrête là.
    d = compteur(tmp_path / "net", ihm={"on": True, "zone": ZONE})
    genere(d)
    p = lance(croise(d), cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1"}) == (200, OUI)
    p.attend(lambda q: q.valeurs.get("tours", 0) >= 3)
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0 and p.sorties == []


def test_boites_de_dialogue(tmp_path, prefixe, lance):
    """Les boîtes de dialogue : dans la fenêtre d'un programme à IHM ; dans la console d'un programme qui n'en a pas, où
    ce qu'on tape arrive en UTF-8."""
    d = avec_ihm(projet(tmp_path, {"Main": dialogues()}, nom="Boites"), {"on": True, "zone": ZONE})
    genere(d)
    p = lance(croise(d), cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True}) == (200, OUI)
    assert p.boite() == MESSAGE
    assert p.demande("POST", "/answer", {"id": 1, "button": 0}) == (200, OUI)
    assert p.boite() == QUESTION
    assert p.demande("POST", "/answer", {"id": 2, "button": 1}) == (200, OUI)
    assert p.boite() == SAISIE
    assert p.demande("POST", "/answer", {"id": 3, "button": 0, "text": "Zoé"}) == (200, OUI)
    p.attend(lambda q: q.dernier["done"])
    assert (p.valeurs["oui"], p.valeurs["nom"], p.valeurs["valide"]) == (False, "Zoé", True)
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0 and p.sorties == ["oui = false", "nom = Zoé", "validé = true"]
    genere(d, "--sans-ihm")
    exe = croise(d)
    assert sous_systeme(exe) == 3
    code, out, err = wine(prefixe, exe, cwd=d, entree="oui\nLéa\n")
    assert (code, out.splitlines(), err) == (0, ["Banc : Prêt ?", "Continuer ? (o/n) Votre nom [personne] oui = true", "nom = Léa", "validé = true"], ""), (code, out, err)


def test_des_popups(tmp_path, prefixe, lance):
    """Les popups (après la 0.62), sous Windows : le programme de DemoPopups, où chaque bouton de la fenêtre ouvre la sienne ; ce
    qu'on y répond revient au diagramme, accents compris. Puis une popup de chaque sorte dans la console d'un programme qui n'a
    pas de fenêtre, où ce qu'on tape arrive en UTF-8."""
    d = str(tmp_path / "DemoPopups")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoPopups"), d)
    genere(d)
    p = lance(croise(d), cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True}) == (200, OUI)
    joue_l_exemple(p, lambda chemin, corps: p.demande("POST", chemin, corps))
    assert p.sortie() == 0
    d = projet(tmp_path, {"Main": les_six()}, nom="Console")
    genere(d)
    code, out, err = wine(prefixe, croise(d), cwd=d, entree=TAPE)
    assert (code, err) == (0, ""), (code, out, err)
    dans_la_console(out)


@a_l_ecran
def test_des_popups_de_bureau(tmp_path, outil, ecran):  # noqa: F811
    """Les mêmes dans une fenêtre de bureau, sous Windows : la suite de tests/test_vue_bureau_popups.py, répondue au clavier et à la
    souris, et ce que le diagramme en a reçu. Sans les polices de Windows, que Wine n'a pas, les points de suspension s'écrivent « ... »."""
    d = vue(projet(tmp_path, {"Main": suite()}, nom="Popups"), bureau({"format": 2, "window": {"title": "Popups", "w": 620, "h": 460}, "items": []}), {})
    code, out = filaire(outil, "build", "Popups", cwd=tmp_path, delai=1200)
    assert code == 0, out[-3000:]
    gestes = [x.strip() + (".json" if "etat:" in x else "") for x in SCENARIO.replace("=Choisir…", "~Choisir").strip().splitlines()]
    (tmp_path / "scenario.txt").write_text("\n".join(gestes), encoding="utf-8")
    code, sortie, erreurs = wine(outil[1], os.path.join(d, "build", "bin", "Popups.exe"), cwd=tmp_path, delai=180, **ecran, FILAIRE_BUREAU_SCRIPT="@scenario.txt")
    assert code == 0 and "scénario" not in erreurs, (code, sortie, erreurs)
    assert rendu(sortie.splitlines()) == RENDU, sortie
    natures = [releve(tmp_path, f"p{k}")["dialog"]["nature"] for k in range(len(SUITE))]
    assert natures == [reglages.get("nature", "") for _, reglages, _ in SUITE], natures


def test_des_globales_sur_une_ihm(tmp_path, prefixe, lance):
    """Des variables globales sur une IHM (après la 0.62) : le programme de DemoGlobalesIHM, compilé pour Windows. Ses
    globales sont des commandes et des indicateurs qui s'inscrivent avant main, dans l'ordre que l'éditeur de liens leur
    donne : la page les trouve toutes, règle la consigne qu'un sous-VI lit et lit la tension qu'il écrit ; un indicateur et
    une constante ne se règlent pas, un bouton ne s'y arme pas ; la globale d'arrêt finit la boucle, et le programme. Un
    sous-VI exécuté seul, comme l'éditeur le lance : la valeur de départ arrive à une globale qui existait déjà."""
    d = str(tmp_path / "DemoGlobalesIHM")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoGlobalesIHM"), d)
    genere(d)
    exe = croise(d)
    assert sous_systeme(exe) == 2
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    liees = json.loads(p.brut("GET", "/vue.json")[1].decode("utf-8"))["variables"]
    assert [(x["id"], x["scope"], x["role"]) for x in liees] == [("g1", "global", "control"), ("g2", "global", "indicator"), ("g3", "global", "indicator"),
                                                                 ("g4", "global", "indicator"), ("g5", "global", "indicator"), ("g6", "global", "control")]
    pres = lambda x, consigne: abs(x - consigne) <= 0.3001                    # noqa: E731 — la tension : la consigne, à 0,3 V près
    assert p.demande("POST", "/hello", {"page": "p1", "traced": {"g3": 64}, "dialogs": True}) == (200, OUI)
    p.attend(lambda q: q.valeurs.get("g5", 0) >= 3 and "g3" in q.valeurs)
    assert p.valeurs["g1"] == 5 and p.valeurs["g2"] == 0.2 and pres(p.valeurs["g3"], 5) and p.valeurs["g6"] is False
    assert p.demande("POST", "/set", {"id": "g1", "value": 8})[1]["ok"] is True
    p.attend(lambda q: q.valeurs.get("g1") == 8 and pres(q.valeurs["g3"], 8))
    assert p.demande("POST", "/set", {"id": "g3", "value": 1})[1]["ok"] is False and p.demande("POST", "/set", {"id": "g2", "value": 1})[1]["ok"] is False
    arme = p.demande("POST", "/set", {"id": "g6", "value": True, "latch": True})[1]
    assert arme["ok"] is False and "un bouton ne s'y arme pas" in arme["error"], arme
    trace = p.etat(0)["trails"]["g3"]
    assert len(trace["p"]) >= 6 and all(pres(y, 8) or pres(y, 5) for y in trace["p"][1::2]), trace
    assert p.demande("POST", "/set", {"id": "g6", "value": True})[1]["ok"] is True
    p.attend(lambda q: q.dernier["done"])
    assert p.dernier["code"] == 0 and p.dernier["closing"] is True
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0 and p.sorties == []
    # Un sous-VI exécuté seul : sa consigne, une globale posée en commande sur sa face-avant, reçoit sa valeur de départ.
    genere(d, "--face", "Juger")
    exe = croise(d)
    dossier = os.path.join(d, "build", "face", "face_Juger")
    os.makedirs(dossier)
    with open(os.path.join(dossier, "init.json"), "w", encoding="utf-8") as f:
        json.dump({"token": "abc", "values": {"v1": 7.1, "g1": 7.0}, "latched": [], "traced": {}}, f)
    code, out, err = wine(prefixe, exe, "--filaire-face=build/face/face_Juger", cwd=d)
    assert (code, out, err) == (0, "", ""), (code, out, err)
    with open(os.path.join(dossier, "final.json"), encoding="utf-8") as f:
        final = json.load(f)
    assert final["done"] is True and final["code"] == 0 and final["values"] == {"v1": 7.1, "g1": 7.0, "g2": 0.2, "g4": True}, final


def test_la_structure_d_evenements(tmp_path, prefixe, lance):
    """La structure d'événements (format 46 des VI, après la 0.62) : le programme de DemoEvenements, compilé pour Windows. La
    file de sa structure s'inscrit avant main ; ce que la page règle arrive au cadre qui l'écoute — « Ajouter », un bouton
    armé, avance le total et retombe ; la glissière donne son pas d'avant ; une seconde sans geste allume « veille » ;
    « Quitter » finit la boucle. La fenêtre fermée pendant que la structure attend : sa commande d'arrêt passe à vrai, et son
    cadre finit le programme. En programme de console, sans fenêtre, « fenêtre fermée » arrive aussitôt."""
    d = str(tmp_path / "DemoEvenements")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoEvenements"), d)
    genere(d)
    exe = croise(d)
    assert sous_systeme(exe) == 2
    appuie = lambda p, ident: p.demande("POST", "/set", {"id": ident, "value": True, "latch": True})[1]   # noqa: E731 — un bouton armé
    sorties = lambda lignes: dict(ligne.split(" = ", 1) for ligne in lignes if " = " in ligne)             # noqa: E731
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True}) == (200, OUI)
    p.attend(lambda q: q.valeurs.get("v9") is True)                                    # une seconde sans geste : la veille
    for n in (1, 2, 3):
        assert appuie(p, "v1")["ok"] is True
        p.attend(lambda q: q.valeurs.get("v5") == n and q.valeurs.get("v1") is False)  # un pas, et le bouton est retombé
    assert p.valeurs["v6"] == "ajouter" and p.valeurs["v7"] > 0 and p.dernier["done"] is False
    assert p.demande("POST", "/set", {"id": "v2", "value": 4})[1]["ok"] is True
    p.attend(lambda q: q.valeurs.get("v6") == "pas")
    assert p.valeurs["v8"] == 1 and p.valeurs["v5"] == 3                               # le pas d'avant ; le total n'a pas bougé
    assert appuie(p, "v1")["ok"] is True
    p.attend(lambda q: q.valeurs.get("v5") == 7)
    assert appuie(p, "v3")["ok"] is True
    p.attend(lambda q: q.valeurs.get("v5") == 0 and q.valeurs.get("v6") == "remettre à zéro")
    assert appuie(p, "v4")["ok"] is True
    p.attend(lambda q: q.dernier["done"])
    assert p.dernier["code"] == 0 and p.dernier["closing"] is True
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0
    assert sorties(p.sorties)["total"] == "0" and sorties(p.sorties)["dernier geste"] == "remettre à zéro" and len(p.sorties) == 5, p.sorties
    # La fenêtre fermée pendant que la structure attend.
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True}) == (200, OUI)
    assert appuie(p, "v1")["ok"] is True
    p.attend(lambda q: q.valeurs.get("v5") == 1)
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0 and sorties(p.sorties)["total"] == "1", p.sorties
    # Sans IHM : un programme de console, qui ne reçoit aucun geste.
    genere(d, "--sans-ihm")
    exe = croise(d)
    assert sous_systeme(exe) == 3
    code, out, err = wine(prefixe, exe, "--pas=3", cwd=d)
    assert (code, err) == (0, "") and sorties(out.splitlines()) == {"total": "0", "dernier geste": "", "instant du geste": "0", "pas d'avant": "0", "veille": "false"}, (code, out, err)


def test_le_noeud_proprietes(tmp_path, prefixe, lance):
    """Le nœud « Propriétés » (format 47 des VI, après la 0.62) : le programme de DemoProprietes, compilé pour Windows. Les
    réglages que son diagramme écrit voyagent avec l'état que la page lit : le maximum du cadran suit le calibre, son repère
    le seuil, sa couleur et le texte du décor le dépassement ; le maximum relu par un autre nœud est celui qui vient d'être
    écrit. « Quitter » finit la boucle. En programme de console, sans IHM, rien ne voyage et le maximum relu est absent."""
    d = str(tmp_path / "DemoProprietes")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoProprietes"), d)
    genere(d)
    exe = croise(d)
    assert sous_systeme(exe) == 2
    sorties = lambda lignes: dict(ligne.split(" = ", 1) for ligne in lignes if " = " in ligne)             # noqa: E731
    regle = lambda q, ident, valeur: q.demande("POST", "/set", {"id": ident, "value": valeur})[1]["ok"]    # noqa: E731
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True}) == (200, OUI)
    p.attend(lambda q: q.valeurs.get("v4.max") == 10 and q.valeurs.get("v4.mark") == 7 and q.valeurs.get("v5") == 10)
    assert regle(p, "v2", 0) is True
    p.attend(lambda q: q.valeurs.get("v4.mark") == 0 and q.valeurs.get("v4.color") == "red" and q.valeurs.get("#d3.text") == "Au-dessus du seuil")
    assert regle(p, "v2", 100) is True
    p.attend(lambda q: q.valeurs.get("v4.mark") == 10 and q.valeurs.get("v4.color") == "green" and q.valeurs.get("#d3.text") == "Dans la plage")
    assert regle(p, "v1", True) is True
    p.attend(lambda q: q.valeurs.get("v4.max") == 100 and q.valeurs.get("v4.mark") == 100 and q.valeurs.get("v5") == 100)
    assert p.dernier["done"] is False
    assert p.demande("POST", "/set", {"id": "v3", "value": True, "latch": True})[1]["ok"] is True          # « Quitter », un bouton armé
    p.attend(lambda q: q.dernier["done"])
    assert p.dernier["code"] == 0
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0
    assert sorties(p.sorties)["pleine échelle lue"] == "100" and len(p.sorties) == 2, p.sorties
    # Sans IHM : un programme de console, un tour de boucle. Rien ne voyage : le maximum relu est le réglage absent.
    genere(d, "--sans-ihm")
    exe = croise(d)
    assert sous_systeme(exe) == 3
    code, out, err = wine(prefixe, exe, "--quitter=true", cwd=d)
    assert (code, err) == (0, "") and sorties(out.splitlines()) == {"tension": "5", "pleine échelle lue": "nan"}, (code, out, err)


def test_les_vi_de_rappel(tmp_path, prefixe, lance):
    """Les VI de rappel (format 50 des VI, après la 0.62) : le programme de DemoRappels, compilé pour Windows. Sa table
    s'inscrit avant main ; « Exécuter l'IHM » attend les gestes, et chacun appelle le VI de sa commande, avec sa source, sa
    valeur et celle d'avant : « Régler » pour la consigne et la charge, « Commuter » pour « Marche » et « Arrêt », des boutons
    armés, qui retombent. « Quitter » rend la main avec le code 1 ; la fenêtre fermée, avec 0. En programme de console, sans
    fenêtre, « Exécuter l'IHM » rend la main aussitôt."""
    d = str(tmp_path / "DemoRappels")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoRappels"), d)
    genere(d)
    exe = croise(d)
    assert sous_systeme(exe) == 2
    sorties = lambda lignes: dict(ligne.split(" = ", 1) for ligne in lignes if " = " in ligne)             # noqa: E731
    regle = lambda q, ident, valeur, **plus: q.demande("POST", "/set", {"id": ident, "value": valeur, **plus})[1]["ok"]     # noqa: E731
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True}) == (200, OUI)
    p.attend(lambda q: q.valeurs.get("g1") == 12 and q.valeurs.get("g3") is False)
    assert regle(p, "g1", 15) is True
    p.attend(lambda q: q.valeurs.get("g7", "").startswith("consigne : 12 → 15, à "))
    assert p.valeurs["g4"] == 0                                                        # la sortie est coupée
    assert regle(p, "v1", True, latch=True) is True
    p.attend(lambda q: q.valeurs.get("g4") == 15 and q.valeurs.get("g5") == 0.75 and q.valeurs.get("g6") == 11.25 and q.valeurs.get("v1") is False)
    assert p.valeurs["g3"] is True and p.valeurs["g7"] == "marche"
    assert regle(p, "g2", 50) is True
    p.attend(lambda q: q.valeurs.get("g5") == 0.3 and q.valeurs.get("g7", "").startswith("charge : 20 → 50, à "))
    assert regle(p, "v2", True, latch=True) is True
    p.attend(lambda q: q.valeurs.get("g4") == 0 and q.valeurs.get("g7") == "arrêt")
    assert p.dernier["done"] is False
    assert regle(p, "v3", True, latch=True) is True
    p.attend(lambda q: q.dernier["done"])
    assert p.dernier["code"] == 0
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0 and sorties(p.sorties) == {"code": "1", "fenêtre fermée": "false"}, p.sorties
    # La fenêtre fermée pendant que « Exécuter l'IHM » attend.
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True}) == (200, OUI)
    p.attend(lambda q: q.valeurs.get("g1") == 12)
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0 and sorties(p.sorties) == {"code": "0", "fenêtre fermée": "true"}, p.sorties
    # Sans IHM : un programme de console, qui n'a pas de fenêtre à attendre.
    genere(d, "--sans-ihm")
    exe = croise(d)
    assert sous_systeme(exe) == 3
    code, out, err = wine(prefixe, exe, cwd=d)
    assert (code, err) == (0, "") and sorties(out.splitlines()) == {"code": "0", "fenêtre fermée": "true"}, (code, out, err)


def test_les_gestes_sur_un_element(tmp_path, prefixe, lance):
    """Les gestes sur un élément (format 51 des VI, après la 0.62) : le programme de DemoGestes, compilé pour Windows. Son
    premier état dit ce qu'il attend ; un clic sur le plan envoie le robot là où l'on clique, un double clic le ramène au
    centre, une flèche déplace sa cible. En programme de console, sans fenêtre, il finit aussitôt."""
    d = str(tmp_path / "DemoGestes")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoGestes"), d)
    genere(d)
    exe = croise(d)
    assert sous_systeme(exe) == 2
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True}) == (200, OUI)
    ou = lambda q: (q.valeurs.get("#d2.x"), q.valeurs.get("#d2.y"))                                         # noqa: E731 — le coin du robot, à douze pixels de son centre
    p.attend(lambda q: ou(q) == (148, 113))
    annonce = lambda cible, sorte, **quoi: p.demande("POST", "/set", {"id": cible, "event": sorte, **quoi})                  # noqa: E731
    assert annonce("#d1", "click", x=60, y=200) == (200, OUI)
    p.attend(lambda q: ou(q) == (48, 188) and q.valeurs["v4"] == "clic")
    assert annonce("#d1", "double", x=60, y=200) == (200, OUI)
    p.attend(lambda q: ou(q) == (148, 113) and q.valeurs["v4"] == "double clic")
    assert annonce("", "key", key="Droite") == (200, OUI)
    p.attend(lambda q: ou(q) == (168, 113) and (q.valeurs["v4"], q.valeurs["v5"]) == ("touche", "Droite"))
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0
    genere(d, "--sans-ihm")
    exe = croise(d)
    assert sous_systeme(exe) == 3
    code, out, err = wine(prefixe, exe, cwd=d)
    assert (code, err) == (0, "") and out.splitlines() == ["cible x = 160", "cible y = 125", "touche = ", "dernier geste = "], (code, out, err)


def test_le_noeud_methode(tmp_path, prefixe, lance):
    """Le nœud « Méthode » (format 52 des VI, après la 0.62) : le programme de DemoMethodes, compilé pour Windows. Les ordres de
    son diagramme arrivent à la page avec l'état : le carnet montre sa dernière ligne, le champ reprend le clavier, le graphe
    s'efface. « Quitter » ferme la fenêtre : la page l'apprend, et le programme finit. En programme de console, sans fenêtre,
    il finit aussitôt."""
    d = str(tmp_path / "DemoMethodes")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoMethodes"), d)
    genere(d)
    exe = croise(d)
    assert sous_systeme(exe) == 2
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True, "traced": {"v6": 200}}) == (200, OUI)
    p.attend(lambda q: "v6" in q.valeurs)
    regle = lambda ident, valeur, **k: p.demande("POST", "/set", {"id": ident, "value": valeur, **k})[1]["ok"]     # noqa: E731
    assert regle("v1", "ça chauffe") is True
    p.attend(lambda q: "calls" in q.dernier)
    assert [(o["id"], o["do"], o.get("line")) for o in p.dernier["calls"]] == [("v7", "scroll", -1), ("v1", "focus", None)], p.dernier
    p.attend(lambda q: (q.valeurs["v1"], q.valeurs["v7"]) == ("", "ça chauffe\n"))
    assert regle("v3", True, latch=True) is True                    # un bouton armé, comme le suivant
    p.attend(lambda q: "calls" in q.dernier)
    assert [(o["id"], o["do"]) for o in p.dernier["calls"]] == [("v6", "clear")] and p.dernier["calls"][0]["trails"]["v6"] > 1, p.dernier
    assert regle("v5", True, latch=True) is True
    p.attend(lambda q: q.dernier.get("closing") is True)
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0
    genere(d, "--sans-ihm")
    exe = croise(d)
    assert sous_systeme(exe) == 3
    code, out, err = wine(prefixe, exe, cwd=d)
    assert (code, err) == (0, "") and out.splitlines() == ["carnet = ", "mesure = 0"], (code, out, err)


def test_une_case_et_une_branche(tmp_path, prefixe, lance):
    """Une case d'un tableur, une branche d'un arbre (format 53 des VI, après la 0.62) : le programme de DemoCases, compilé pour
    Windows. Son premier état dit ce qu'il attend ; une case réglée ne fait contrôler que sa ligne, une case choisie se nomme,
    une pièce ouverte montre ses cotes, accents compris. En programme de console, sans fenêtre, il finit aussitôt."""
    d = str(tmp_path / "DemoCases")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoCases"), d)
    genere(d)
    exe = croise(d)
    assert sous_systeme(exe) == 2
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True}) == (200, OUI)
    controles = lambda q: [ligne["f3"] for ligne in q.valeurs.get("v2", [])]                                # noqa: E731
    p.attend(lambda q: controles(q) == [1] * 5)
    annonce = lambda cible, sorte, *cases: p.demande("POST", "/set", {"id": cible, "event": sorte, "at": list(cases)})       # noqa: E731
    releve = p.valeurs["v1"]
    releve[1]["f4"] = 45.02
    assert p.demande("POST", "/set", {"id": "v1", "value": releve})[1]["ok"] is True
    assert annonce("#releve", "cell", [1, 3, "mesurée"], [4, 3, "mesurée"]) == (200, OUI)
    p.attend(lambda q: controles(q) == [1, 2, 1, 1, 2])
    assert [ligne["f2"] for ligne in p.valeurs["v2"]] == ["bonne", "bonne", "bonne", "bonne", "à reprendre"], p.valeurs["v2"]
    assert annonce("#releve", "pick", [2, 1, "visée"]) == (200, OUI)
    p.attend(lambda q: q.valeurs["v5"] == "case choisie : visée, ligne 2")
    assert annonce("#pieces", "open", [-1, -1, "Bride"]) == (200, OUI)
    p.attend(lambda q: (q.valeurs["v5"], q.valeurs["v3"]) == ("branche ouverte : Bride", ["Carter/…", "Arbre/…", "Bride", "Bride/Perçages", "Bride/Planéité"]))
    assert annonce("#pieces", "fold", [-1, -1, "Bride"]) == (200, OUI)
    p.attend(lambda q: q.valeurs["v5"] == "branche refermée : Bride")
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0
    genere(d, "--sans-ihm")
    exe = croise(d)
    assert sous_systeme(exe) == 3
    code, out, err = wine(prefixe, exe, cwd=d)
    assert (code, err) == (0, "") and out.count("contrôles: 1") == 5 and "dernier geste = \n" in out.replace("\r", ""), (code, out, err)


def test_un_element_recu_sur_un_fil(tmp_path, prefixe, lance):
    """Un élément visé par son ID (format 54 des VI, après la 0.62) : le programme de DemoVoies, compilé pour Windows. La boucle
    prépare ses huit boutons rotatifs, accents compris ; le même VI de rappel colore celui qu'on règle, et le remet avec les
    autres. En programme de console, sans fenêtre, il finit aussitôt."""
    d = str(tmp_path / "DemoVoies")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoVoies"), d)
    genere(d)
    exe = croise(d)
    assert sous_systeme(exe) == 2
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="aucun", FILAIRE_IHM_GRACE_MS="300").adresse()
    assert p.demande("POST", "/hello", {"page": "p1", "dialogs": True}) == (200, OUI)
    p.attend(lambda q: "v8.mark" in q.valeurs)
    assert [(p.valeurs[f"v{k}.label"], p.valeurs[f"v{k}.mark"]) for k in (1, 5, 8)] == [("cœur", 1.2), ("bus", 5), ("télécom", 48)], p.valeurs
    regle = lambda ident, valeur, **k: p.demande("POST", "/set", {"id": ident, "value": valeur, **k})[1]["ok"]     # noqa: E731
    assert regle("v8", 47.5) is True
    p.attend(lambda q: (q.valeurs.get("v8.color"), q.valeurs["g1"]) == ("green", "télécom : 47.50 V, bonne"))
    assert regle("v2", 3) is True
    p.attend(lambda q: (q.valeurs.get("v2.color"), q.valeurs["g1"]) == ("red", "mémoire : 3.00 V, hors tolérance"))
    assert "v1.color" not in p.valeurs, p.valeurs
    assert regle("v9", True, latch=True) is True
    p.attend(lambda q: q.valeurs["g1"] == "Toutes les voies sont à zéro.")
    assert (p.valeurs["v2"], p.valeurs["v8"], p.valeurs["v8.color"]) == (0, 0, ""), p.valeurs
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0
    genere(d, "--sans-ihm")
    exe = croise(d)
    assert sous_systeme(exe) == 3
    code, out, err = wine(prefixe, exe, cwd=d)
    assert (code, err) == (0, ""), (code, out, err)


# --- les fils détachés ------------------------------------------------------------------------------------------------------

BANC_FILS = os.path.join(ROOT, "tests", "banc_fils_detaches.cpp")
RESSOURCES = os.path.join(ROOT, "resources")
# Ce que Filaire emploie pour lancer un fil détaché : les options du banc, ce qui se compile avec lui, ses bibliothèques.
FILS_DETACHES = {
    "fenetre": (["-DBANC_FENETRE", "-I", RESSOURCES], [os.path.join(RESSOURCES, "ihm_transport.cpp")], []),
    "liaison": (["-DBANC_LIAISON", "-I", RESSOURCES], [], []),
    "outil": (["-DBANC_OUTIL"], [os.path.join(ROOT, "src", source) for source in ("http.cpp", "json.cpp", "util.cpp")], ["-lws2_32"]),
}


def lance_vers_un_fichier(commande, env, tmp_path):
    """Un programme de Windows lancé, sa sortie dans un fichier : dans un tube, les services de Wine qui en héritent
    retarderaient sa fin."""
    sortie = str(tmp_path / "sortie.txt")
    with open(sortie, "wb") as f:
        r = subprocess.run([WINE, *commande], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.DEVNULL, env=env, timeout=120)
    with open(sortie, "rb") as f:
        return r.returncode, texte(f.read())


def banc_fils(d, nom):
    """Le banc compilé pour Windows : avec l'une des trois fonctions, ou, sans nom connu, avec std::thread(f).detach()."""
    options, sources, libs = FILS_DETACHES.get(nom, ([], [], []))
    exe = os.path.join(d, nom + ".exe")
    r = subprocess.run([GXX, "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror", *options, "-static", "-o", exe, BANC_FILS, *sources, *libs],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:3000]
    return exe


@pytest.mark.parametrize("nom", sorted(FILS_DETACHES))
def test_un_fil_detache_tourne_toujours(tmp_path, prefixe, nom):
    """Deux cents fils très courts, lancés à la suite par ce que Filaire emploie pour lancer un fil détaché — celui de chaque
    requête du serveur de la face-avant (fenetre), les travaux en arrière-plan d'une liaison (liaison), le serveur de
    l'éditeur (outil) : tous ont tourné, dans cent programmes de suite. Avec std::thread(f).detach(), ce que Filaire
    faisait jusqu'à la 0.61, un programme sur sept environ perd un fil ou plante, sous ce Wine et avec ce MinGW."""
    exe = banc_fils(str(tmp_path), nom)
    sortie = str(tmp_path / "sortie.txt")
    mauvais = []
    for k in range(100):
        # Dans un fichier, pas dans un tube : les services de Wine, quand ils redémarrent avec un programme, héritent de ses
        # flux, et un tube ne finirait qu'avec eux — deux secondes et demie par programme, au lieu de quinze centièmes.
        with open(sortie, "wb") as f:
            r = subprocess.run([WINE, exe, "200"], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.DEVNULL, env=prefixe, timeout=60)
        with open(sortie, "rb") as f:
            out = texte(f.read())
        if (r.returncode, out.split()) != (0, ["200", "200"]):
            mauvais.append((k, r.returncode, out.strip()))
    assert not mauvais, (len(mauvais), mauvais[:5])


@pytest.mark.parametrize("options, attendu", [([], (0, "fiches restantes : 1")), (["-DBANC_THREAD_LOCAL"], (77, ""))], ids=["runtime", "thread_local"])
def test_un_fil_qui_finit(tmp_path, prefixe, options, attendu):
    """Ce que chaque fil a à lui est détruit avant que sa mémoire soit rendue. Avec un « thread_local », ce que faisait le runtime
    jusqu'à la 0.62, MinGW-w64 fait l'inverse : un programme à tâches ou à boucle parallèle plantait ou se bloquait au hasard (vu
    le 31 décembre 2026 sur le PC de l'utilisateur). Le banc remplit la mémoire rendue : la faute s'y voit à tous les coups."""
    exe = str(tmp_path / "banc.exe")
    r = subprocess.run([GXX, "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-I", RESSOURCES, *options, "-static", "-Wl,--wrap=free", "-o", exe,
                        os.path.join(ROOT, "tests", "banc_fin_de_fil.cpp")], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:3000]
    code, out = lance_vers_un_fichier([exe], prefixe, tmp_path)
    assert (code, out.strip()) == attendu


# --- l'environnement d'un programme lancé par l'outil ----------------------------------------------------------------------------

def test_l_environnement_d_un_programme(tmp_path, prefixe):
    """Ce que l'outil donne à un programme qu'il lance (src/process.cpp), sous Windows : des variables de plus, qui remplacent
    celles du même nom quelle que soit leur casse, et des dossiers en tête du PATH, que Windows écrit parfois « Path ». Et ce
    que devient un programme qu'un antivirus retient, quand on l'arrête, ou quand l'outil est tué."""
    exe = str(tmp_path / "banc_processus.exe")
    r = subprocess.run([GXX, "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror", "-static", "-o", exe, BANC_PROCESSUS, *SOURCES_PROCESSUS],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:3000]
    env = dict(prefixe, BANC_HERITEE="héritée", LC_ALL="C.UTF-8")   # sans elle, Wine lirait la variable d'ici dans une autre page de codes
    code, out = lance_vers_un_fichier([exe], env, tmp_path)
    assert code == 0, out
    # Le PATH de ce Windows, tel que le programme lancé sans rien de plus le voit.
    code, chemin = lance_vers_un_fichier([exe, "--dit", "PATH"], env, tmp_path)
    assert code == 0 and chemin.startswith("PATH=") and chemin.endswith(" (1)\n"), chemin
    # Le banc récrit ce que l'enfant a écrit : chaque fin de ligne y gagne un « \r » de plus.
    assert out.replace("\r", "") == environnement_attendu(chemin[len("PATH="):-len(" (1)\n")], ";")
    # « Arrêter » pressé pendant qu'un antivirus retient le programme : il ne doit rien exécuter.
    code, out = lance_vers_un_fichier([exe, "--arrete", windows(str(tmp_path / "temoin"))], env, tmp_path)
    assert (code, out.replace("\r", "").splitlines()) == (0, ["arrêté : lancé 1, code 1, écrit [], témoin 0", "laissé faire : lancé 1, code 0, écrit [parti], témoin 1"])
    # L'outil tué pendant ce temps : son enfant, qui n'est pas encore parti, finit avec lui.
    code, out = lance_vers_un_fichier([exe, "--orphelin"], env, tmp_path)
    assert (code, out.strip()) == (0, "outil tué pendant le lancement : code 3, enfant fini")


# --- la fenêtre --------------------------------------------------------------------------------------------------------------

FAUX_NAVIGATEUR = r"""
// Un faux navigateur : écrit sa ligne de commande (en UTF-8) dans le fichier que dit FAUX_NAV_JOURNAL, puis vit le temps que
// dit FAUX_NAV_MS (toujours, sans elle).
#include <windows.h>
#include <cstdio>
#include <cstdlib>
#include <string>
int main()
{
    const wchar_t* line = GetCommandLineW();
    const int n = WideCharToMultiByte(CP_UTF8, 0, line, -1, nullptr, 0, nullptr, nullptr);
    std::string utf8(static_cast<size_t>(n > 0 ? n - 1 : 0), '\0');
    if (n > 1) WideCharToMultiByte(CP_UTF8, 0, line, -1, &utf8[0], n, nullptr, nullptr);
    if (const char* journal = std::getenv("FAUX_NAV_JOURNAL")) {
        if (FILE* f = std::fopen(journal, "wb")) {
            std::fwrite(utf8.data(), 1, utf8.size(), f);
            std::fclose(f);
        }
    }
    const char* ms = std::getenv("FAUX_NAV_MS");
    Sleep(ms ? static_cast<DWORD>(std::atoi(ms)) : INFINITE);
    return 0;
}
"""


@pytest.fixture(scope="module")
def navigateur(tmp_path_factory):
    d = tmp_path_factory.mktemp("faux navigateur")                # une espace dans son chemin : la ligne de commande la garde
    source = d / "nav.cpp"
    source.write_text(FAUX_NAVIGATEUR, encoding="utf-8")
    exe = str(d / "nav.exe")
    r = subprocess.run([GXX, "-static", "-O1", "-o", exe, str(source)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:2000]
    return exe


def windows(chemin):
    """Un chemin de Linux tel que Wine le montre aux programmes : sur le lecteur Z:."""
    return "Z:" + chemin.replace("/", "\\")


def ligne_du_navigateur(journal, delai=30):
    limite = time.time() + delai
    while time.time() < limite:
        try:
            with open(journal, encoding="utf-8") as f:
                ligne = f.read()
            if ligne:
                return ligne
        except OSError:
            pass
        time.sleep(0.02)
    raise AssertionError("le navigateur n'a pas été lancé")


def test_fenetre(tmp_path, prefixe, lance, navigateur):
    """Le programme lance le navigateur qu'on lui donne (CreateProcessW) : en fenêtre d'application sur sa page, avec un
    profil à lui sous %LOCALAPPDATA%\\Filaire\\IHM\\<programme>, créé avec son témoin de premier lancement, et à la taille de
    la zone. Quand ce navigateur s'arrête et que plus aucune page ne parle, la fenêtre est fermée : le programme finit. Un
    navigateur introuvable : le programme le dit et rend 3."""
    d = compteur(tmp_path)
    genere(d)
    exe = croise(d)
    journal = str(tmp_path / "journal.txt")
    commun = {"FILAIRE_IHM_BROWSER": windows(navigateur), "FAUX_NAV_JOURNAL": windows(journal), "FILAIRE_IHM_GONE_MS": "400", "FILAIRE_IHM_HANDOFF_MS": "300",
              "FILAIRE_IHM_GRACE_MS": "300"}
    p = lance(exe, cwd=d, FAUX_NAV_MS="2500", **commun)
    ligne = ligne_du_navigateur(journal)
    m = re.fullmatch(r'"?(.+?nav\.exe)"? --app=(http://127\.0\.0\.1:\d+/\?t=[0-9a-f]{32}) --user-data-dir=(\S+) --no-first-run --no-default-browser-check --disable-sync '
                     r"--hide-crash-restore-bubble --disable-popup-blocking --window-size=516,419", ligne)
    assert m, ligne
    assert m.group(1) == windows(navigateur) and ligne.startswith('"')                 # son chemin a une espace : entre guillemets
    assert re.fullmatch(r"C:\\users\\[^\\]+\\AppData\\Local\\Filaire\\IHM\\Compteur", m.group(3)), m.group(3)
    profil = os.path.join(prefixe["WINEPREFIX"], "drive_c", *m.group(3)[3:].split("\\"))
    assert os.path.isdir(profil) and os.path.isfile(os.path.join(profil, "First Run"))
    p.adresse(m.group(2))
    assert p.demande("POST", "/hello", {"page": "p1"}) == (200, OUI)
    p.attend(lambda q: q.valeurs.get("tours", 0) >= 3)
    # Le navigateur vit encore : la page se tait, mais rien ne dit que la fenêtre est fermée.
    assert p.p.poll() is None
    # Il s'arrête (2,5 s après son lancement) ; plus aucune page ne parle : la fenêtre est fermée, la commande d'arrêt joue.
    assert p.sortie(delai=20) == 0
    assert len(p.sorties) == 3 and p.sorties[1].startswith("tours = ")
    # Un profil déjà là : le témoin n'est pas refait, et un profil imposé est pris tel quel.
    os.remove(os.path.join(profil, "First Run"))
    os.remove(journal)
    autre = str(tmp_path / "profil à moi")
    p = lance(exe, cwd=d, FAUX_NAV_MS="700", FILAIRE_IHM_FIRST_MS="1500", **commun)
    assert "--user-data-dir=" + m.group(3) + " " in ligne_du_navigateur(journal)
    assert p.sortie(delai=30) == 3                                                      # personne ne vient : il le dit, et finit
    assert any("sa page ne s'est pas présentée" in x for x in p.erreurs) and not os.path.exists(os.path.join(profil, "First Run"))
    os.remove(journal)
    p = lance(exe, cwd=d, FAUX_NAV_MS="700", FILAIRE_IHM_PROFILE=windows(autre), FILAIRE_IHM_FIRST_MS="1500", **commun)
    ligne = ligne_du_navigateur(journal)
    assert f'"--user-data-dir={windows(autre)}"' in ligne, ligne                         # une espace : l'argument entier entre guillemets
    assert p.sortie(delai=30) == 3 and os.path.isfile(os.path.join(autre, "First Run"))
    # Introuvable : le programme s'en remet au navigateur par défaut (ShellExecuteW) ; ici il n'y en a pas, ou sa page ne
    # vient pas. Dans les deux cas le programme le dit, et rend 3.
    p = lance(exe, cwd=d, FILAIRE_IHM_BROWSER="Z:\\nulle\\part\\nav.exe", FILAIRE_IHM_FIRST_MS="1500")
    assert p.sortie(delai=40) == 3
    assert any("La fenêtre du programme ne s'ouvre pas" in x or "sa page ne s'est pas présentée" in x for x in p.erreurs), p.erreurs


FAUX_NAVIGATEUR_A_FENETRES = r"""
// Un faux navigateur qui a des fenêtres, comme un vrai : une cachée, celle de la page, et une bulle qui appartient à
// celle-ci. Il lance un autre programme (lui-même, avec --autre=<son processus>), dont la fenêtre couvre la sienne. Il ajoute
// au fichier que dit FAUX_NAV_JOURNAL sa ligne de commande, puis ce que devient sa fenêtre, une ligne à la fois : « couverte »
// par l'autre ; « devant » ; il la réduit alors, « réduite » ; « rouverte » devant l'autre. Il ouvre enfin « Journal », comme le
// fait une page, et la met derrière la sienne : « derrière » ; « Journal devant » : il finit. Avec FAUX_NAV_COURT, il finit dès
// qu'il a dit « réduite ».
//
// Avec --temoin, il n'est que l'autre programme, et c'est lui qui écrit : « couvre » quand sa fenêtre est devant, « couvert »
// quand une autre passe devant ; il finit.
#include <windows.h>
#include <cstdio>
#include <cstdlib>
#include <cwchar>
#include <string>

static void dit(const wchar_t* ce)
{
    const int n = WideCharToMultiByte(CP_UTF8, 0, ce, -1, nullptr, 0, nullptr, nullptr);
    std::string utf8(static_cast<size_t>(n > 0 ? n : 1), '\0');
    WideCharToMultiByte(CP_UTF8, 0, ce, -1, &utf8[0], n, nullptr, nullptr);
    utf8.back() = '\n';
    if (FILE* f = std::fopen(std::getenv("FAUX_NAV_JOURNAL"), "ab")) {
        std::fwrite(utf8.data(), 1, utf8.size(), f);
        std::fclose(f);
    }
}

static HWND ouvre(const wchar_t* titre, DWORD style, HWND a = nullptr)
{
    static const wchar_t classe[] = L"FauxNavigateur";
    static const ATOM faite = [] {
        WNDCLASSW c{};
        c.lpfnWndProc = DefWindowProcW;
        c.hInstance = GetModuleHandleW(nullptr);
        c.lpszClassName = classe;
        return RegisterClassW(&c);
    }();
    return faite ? CreateWindowExW(0, classe, titre, style, 60, 60, 320, 240, a, nullptr, GetModuleHandleW(nullptr), nullptr) : nullptr;
}

// La première des fenêtres du bureau qui se voit et n'appartient à aucune autre : celle que rien ne couvre.
static BOOL CALLBACK premiere(HWND h, LPARAM p)
{
    if (!IsWindowVisible(h) || GetWindow(h, GW_OWNER)) return TRUE;
    *reinterpret_cast<HWND*>(p) = h;
    return FALSE;
}

// Elle est la première, elle a le clavier, et c'est une fenêtre ordinaire : une autre pourra passer devant.
static bool devant(HWND h)
{
    HWND haut = nullptr;
    EnumWindows(premiere, reinterpret_cast<LPARAM>(&haut));
    return haut == h && !IsIconic(h) && GetForegroundWindow() == h && !(GetWindowLongW(h, GWL_EXSTYLE) & WS_EX_TOPMOST);
}

static void vit(DWORD ms)
{
    MSG m;
    while (PeekMessageW(&m, nullptr, 0, 0, PM_REMOVE)) DispatchMessageW(&m);
    Sleep(ms);
}

int main()
{
    if (const wchar_t* de = std::wcsstr(GetCommandLineW(), L"--autre=")) {
        const HANDLE lui = OpenProcess(SYNCHRONIZE, FALSE, static_cast<DWORD>(std::wcstoul(de + 8, nullptr, 10)));
        SetForegroundWindow(ouvre(L"un autre programme", WS_OVERLAPPEDWINDOW | WS_VISIBLE));
        while (lui && WaitForSingleObject(lui, 0) == WAIT_TIMEOUT) vit(10);
        return 0;
    }
    if (std::wcsstr(GetCommandLineW(), L"--temoin")) {
        const HWND temoin = ouvre(L"un autre programme", WS_OVERLAPPEDWINDOW | WS_VISIBLE);
        SetForegroundWindow(temoin);
        while (!devant(temoin)) vit(10);
        dit(L"couvre");
        while (devant(temoin)) vit(10);
        dit(L"couvert");
        return 0;
    }
    dit(GetCommandLineW());
    ouvre(L"cachée", WS_OVERLAPPEDWINDOW);
    const HWND page = ouvre(L"la page", WS_OVERLAPPEDWINDOW | WS_VISIBLE);
    ouvre(L"une bulle", WS_POPUP | WS_VISIBLE, page);
    wchar_t moi[MAX_PATH] = L"";
    GetModuleFileNameW(nullptr, moi, MAX_PATH);
    std::wstring autre = L"\"" + std::wstring(moi) + L"\" --autre=" + std::to_wstring(GetCurrentProcessId());
    STARTUPINFOW si{};
    si.cb = sizeof si;
    PROCESS_INFORMATION pi{};
    if (!CreateProcessW(nullptr, &autre[0], nullptr, nullptr, FALSE, 0, nullptr, nullptr, &si, &pi)) return 1;
    const auto la_sienne = [&] {
        DWORD qui = 0;
        GetWindowThreadProcessId(GetForegroundWindow(), &qui);
        return qui == pi.dwProcessId;
    };
    while (devant(page) || !la_sienne()) vit(10);
    dit(L"couverte");
    while (!devant(page)) vit(10);
    dit(IsZoomed(page) ? L"devant, agrandie" : L"devant");
    ShowWindow(page, SW_MINIMIZE);
    while (!IsIconic(page)) vit(10);
    dit(L"réduite");
    if (std::getenv("FAUX_NAV_COURT")) return 0;
    while (!devant(page)) vit(10);
    dit(L"rouverte");
    const HWND journal = ouvre(L"Journal", WS_OVERLAPPEDWINDOW | WS_VISIBLE);
    SetWindowPos(journal, HWND_BOTTOM, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE);
    SetForegroundWindow(page);
    while (!devant(page)) vit(10);
    dit(L"derrière");
    while (!devant(journal)) vit(10);
    dit(L"Journal devant");
    return 0;
}
"""


def lit_le_journal(journal, attendu, programme, delai=30):
    """Les lignes du journal d'un faux navigateur, dès que la dernière est celle qu'on attend."""
    limite, lignes_ = time.time() + delai, []
    while time.time() < limite and programme.p.poll() is None:
        if os.path.exists(journal):
            with open(journal, encoding="utf-8") as f:
                lignes_ = f.read().splitlines()
            if lignes_ and re.fullmatch(attendu, lignes_[-1]):
                return lignes_
        time.sleep(0.02)
    raise AssertionError((f"le navigateur n'a pas dit « {attendu} »", lignes_, programme.p.poll()))


def faux_navigateur_a_fenetres(tmp_path):
    source, nav = tmp_path / "nav.cpp", str(tmp_path / "nav.exe")
    source.write_text(FAUX_NAVIGATEUR_A_FENETRES, encoding="utf-8")
    r = subprocess.run([GXX, "-static", "-O1", "-Wall", "-Wextra", "-Werror", "-o", nav, str(source)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[:2000]
    return nav


@a_l_ecran
def test_la_fenetre_passe_devant(tmp_path, prefixe, lance, ecran):  # noqa: F811
    """« Mettre au premier plan » (le nœud « Méthode »), pour un programme dont la fenêtre est celle d'un navigateur : elle passe
    devant celle d'un autre programme qui la couvrait, prend le clavier et reste une fenêtre ordinaire ; réduite, elle se
    rouvre. Les autres fenêtres du navigateur — une cachée, une bulle — n'y sont pour rien. Celle que la page a ouverte à part passe
    devant par son titre, quand la page le demande. Le navigateur est un faux qui a de vraies fenêtres, dans un bureau virtuel de
    Wine ; Windows, le vrai, peut garder le clavier à la fenêtre où l'on travaille (tests/test_fenetre.py joue ce refus)."""
    nav = faux_navigateur_a_fenetres(tmp_path)
    d = avec_ihm(projet(tmp_path, {"Main": banc_des_methodes({"devant": ("front", FENETRE)})}), IHM)
    genere(d)
    exe, journal = croise(d), str(tmp_path / "journal.txt")
    p = lance("explorer", "/desktop=essai,1000x700", windows(exe), cwd=d, **ecran, FILAIRE_IHM_BROWSER=windows(nav), FAUX_NAV_JOURNAL=windows(journal), FILAIRE_IHM_GONE_MS="400")
    # Lancé par l'explorateur, le programme n'a pas de sortie : son adresse est dans la ligne de commande du navigateur.
    lignes_ = lit_le_journal(journal, "couverte", p)
    p.adresse(re.search(r" --app=(\S+)", lignes_[0]).group(1))
    assert p.demande("POST", "/hello", {"page": "p1"}) == (200, OUI)
    p.attend(lambda q: "devant" in q.valeurs)
    for k, dit in enumerate(("réduite", "rouverte")):
        assert p.demande("POST", "/set", {"id": "devant", "value": k == 0})[1]["ok"] is True
        assert [x for x in lit_le_journal(journal, dit if k == 0 else "derrière", p)[1:] if x != "derrière"] == ["couverte", "devant", "réduite", "rouverte"][:3 + k]
        assert "calls" not in p.etat()                              # cet ordre-là n'est pas pour la page
    assert p.demande("POST", "/front", {"title": "Journaux"})[1]["ok"] is False
    assert p.demande("POST", "/front", {"title": "Journal"}) == (200, OUI)
    assert lit_le_journal(journal, "Journal devant", p)[-2:] == ["derrière", "Journal devant"]
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)  # le navigateur a fini : la fenêtre est fermée
    assert p.sortie() == 0


@a_l_ecran
def test_la_fenetre_du_programme_s_agrandit_seule(tmp_path, prefixe, lance, ecran):  # noqa: F811
    """La fenêtre du programme s'ouvre agrandie, et il en a une autre à part. Dit au navigateur, cela les agrandirait toutes : il
    lance donc la sienne à sa taille, et l'agrandit lui-même quand sa page se présente."""
    nav, journal = faux_navigateur_a_fenetres(tmp_path), str(tmp_path / "journal.txt")
    d = programme_du_banc(str(tmp_path), "Face", start="maximized")
    genere(d)
    # Un bureau de Wine à lui : tant que celui de l'essai d'avant se ferme, « explorer » rend aussitôt la main à qui en redemande
    # un du même nom, et le programme passerait pour fini.
    p = lance("explorer", "/desktop=agrandie,1000x700", windows(croise(d)), cwd=d, **ecran, FILAIRE_IHM_BROWSER=windows(nav),
              FAUX_NAV_JOURNAL=windows(journal), FAUX_NAV_COURT="1", FILAIRE_IHM_GONE_MS="400")
    lancee = lit_le_journal(journal, "couverte", p)[0]
    assert "--start-maximized" not in lancee and re.search(r" --window-size=\d+,\d+$", lancee), lancee
    p.adresse(re.search(r" --app=(\S+)", lancee).group(1))
    assert p.demande("POST", "/hello", {"page": "p1"}) == (200, OUI)
    assert lit_le_journal(journal, "réduite", p)[1:] == ["couverte", "devant, agrandie", "réduite"]
    # Laissé en marche, il tiendrait le bureau virtuel où l'essai suivant ouvre sa fenêtre.
    assert p.demande("POST", "/bye", {"page": "p1"}) == (200, OUI)
    assert p.sortie() == 0


@a_l_ecran
def test_la_fenetre_de_bureau_passe_devant(tmp_path, outil, lance, ecran):  # noqa: F811
    """La même méthode, pour une fenêtre de bureau : couverte par celle d'un autre programme, elle passe devant, et reste une
    fenêtre ordinaire, qu'une autre pourra couvrir à son tour. L'ordre est donné une seconde et demie après son bouton : le
    temps, pour l'autre programme, d'ouvrir sa fenêtre."""
    nav, journal = faux_navigateur_a_fenetres(tmp_path), str(tmp_path / "journal.txt")
    noeuds, fils, variables, _ = banc_des_methodes({"tard": ("front", FENETRE)}, attentes={"tard": 1500})
    d = projet(tmp_path, {"Main": (noeuds, fils, variables)}, nom="Devant")
    vue(d, bureau({"format": 2, "window": {"title": "Devant", "w": 420, "h": 260, "stop": "stop"}, "items": [
        {"id": "b_tard", "kind": "button", "var": "tard", "x": 20, "y": 20, "w": 110}, {"id": "niveau", "kind": "field", "var": "niveau", "x": 150, "y": 20, "w": 120}]}), {})
    code, out = filaire(outil, "build", "Devant", cwd=tmp_path, delai=1200)
    assert code == 0, out[-3000:]
    (tmp_path / "scenario.txt").write_text("voir:niveau=7\netat:pret.json\nclic:b_tard\nattendre:4000\netat:fin.json\nfermer", encoding="utf-8")
    p = lance("explorer", "/desktop=essai,1000x700", windows(os.path.join(d, "build", "bin", "Devant.exe")), cwd=str(tmp_path), **ecran, FILAIRE_BUREAU_SCRIPT="@scenario.txt")
    releve(tmp_path, "pret", p.p)
    temoin = lance("explorer", "/desktop=essai,1000x700", windows(nav), "--temoin", cwd=str(tmp_path), **ecran, FAUX_NAV_JOURNAL=windows(journal))
    assert temoin.sortie() == 0
    with open(journal, encoding="utf-8") as f:
        assert f.read().splitlines() == ["couvre", "couvert"]
    fin = releve(tmp_path, "fin", p.p)
    assert not fin["window"]["win32"]["exstyle"] & WS_EX_TOPMOST and fin["ended"] is False, fin["window"]
    assert p.sortie() == 0
