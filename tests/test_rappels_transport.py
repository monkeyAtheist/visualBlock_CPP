"""Les VI de rappel de l'IHM, au plus près (format 50 des VI) : ce que resources/fl_events.h fait des gestes de l'utilisateur
pour un programme dont des commandes disent un VI à appeler « au changement », par le banc tests/banc_rappels.cpp, un
petit programme fait comme le code généré : une table de VI de rappel, et un diagramme qui exécute l'IHM. Les essais
jouent la page.

Ce que le diagramme obtient : le VI de rappel d'une commande que la page règle, avec son nom, sa valeur, celle d'avant
et l'instant du geste ; dans l'ordre, sans perte ; deux VI pour une commande ; rien pour une commande sans VI de rappel,
pour ce que le diagramme écrit lui-même, pour les valeurs de départ. « Quitter l'IHM » depuis un VI de rappel, depuis
une autre tâche, avant d'exécuter ; la fenêtre qui se ferme ; « Traiter les événements » ; un bouton armé ; un VI de
rappel qui traite, qui exécute, qui lève une erreur ; un seul fil à la fois ; une tâche priée de s'arrêter ; une
structure d'événements à côté ; la file pleine ; un programme sans table, sans fenêtre ; la face-avant de l'éditeur.
Puis des fautes posées dans la source, que ces essais doivent voir, et le tout sous ASan et UBSan.

    python3 -m pytest tests/test_rappels_transport.py
"""
import os
import re
import shutil
import subprocess
import time

import pytest

from harness import ROOT
from test_evenements_transport import Labo, OK, Page, geste, regle
from test_ihm_transport import ASAN, VITE, WARNINGS

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
BANC = os.path.join(HERE, "banc_rappels.cpp")
RUNTIME = os.path.join(RESOURCES, "fl_events.h")
# La fermeture de la fenêtre laisse au diagramme de quoi finir : une seconde et demie ici, au lieu de dix, pour qu'un
# diagramme qui ne finit pas (une faute posée) n'attende pas plus.
PRESSE = {**VITE, "FILAIRE_IHM_STOP_MS": "1500"}


def compile_(d, name, *flags, racine=RESOURCES):
    """Le banc, compilé avec le runtime du dossier « racine » : celui du dépôt, ou une copie où une faute est posée."""
    exe = os.path.join(str(d), name)
    sources = [os.path.join(racine, x) for x in ("panel_transport.cpp", "link_transport.cpp", "ihm_transport.cpp")]
    r = subprocess.run(["g++", "-std=c++17", *flags, "-I", racine, "-o", exe, BANC, *sources, "-pthread"], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_rappels"), "banc_rappels", "-O1", *WARNINGS)


@pytest.fixture(scope="module")
def banc_asan(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_rappels_asan"), "banc_rappels_asan", *ASAN)


@pytest.fixture(scope="module")
def banc_tsan(tmp_path_factory):
    """Le banc sous ThreadSanitizer ; l'essai est sauté là où il ne se construit pas, ou ne démarre pas (un noyau dont
    il ne connaît pas la carte de la mémoire)."""
    d = tmp_path_factory.mktemp("banc_rappels_tsan")
    try:
        exe = compile_(d, "banc_rappels_tsan", "-O1", "-g", "-fsanitize=thread")
    except AssertionError as e:
        pytest.skip("ThreadSanitizer ne se construit pas ici : " + str(e)[:200])
    r = subprocess.run([exe, "--sans-fenetre"], capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or "rendu 0 fermée" not in r.stdout:
        pytest.skip("ThreadSanitizer ne démarre pas ici : " + r.stderr[:200])
    return exe


def sans_instant(ligne):
    """« rappel 0 Note marche vrai faux 1234 » sans son instant ; ce qui suit l'instant (« lu:vrai », « fil:second ») reste."""
    return re.sub(r" -?\d+((?: lu:\w+)?(?: fil:\w+)?)$", r"\1", ligne) if " Note " in ligne else ligne


def instant(ligne):
    return int(re.search(r" (-?\d+)(?: lu:\w+)?(?: fil:\w+)?$", ligne).group(1))


class Rappels(Page):
    """Le banc lancé, la page que l'essai joue, et ce que le banc écrit. patience : ce qu'une attente dure au plus, en
    secondes, quand l'essai n'en dit rien — quinze d'office ; moins pour un banc où une faute est posée, qui n'a pas à
    faire attendre longtemps ce qu'il ne fera jamais."""

    def __init__(self, exe, *args, patience=None, **k):
        self.patience = patience or 15
        super().__init__(exe, *args, **k)

    def attend(self, condition, delai=None):
        return super().attend(condition, self.patience if delai is None else min(delai, self.patience))

    def sortie(self, delai=None):
        return super().sortie(self.patience if delai is None else delai)

    def lignes(self, *prefixes):
        return [sans_instant(ligne) for ligne in list(self.sorties) if ligne.startswith(prefixes or ("rappel ",))]

    def attend_lignes(self, combien, *prefixes, delai=None):
        """Les « combien » premières lignes qui commencent ainsi (d'office : les appels des VI de rappel), sans leur instant."""
        limite = time.time() + (self.patience if delai is None else delai)
        while time.time() < limite:
            lues = self.lignes(*prefixes)
            if len(lues) >= combien:
                return lues[:combien]
            assert self.p.poll() is None or len(self.lignes(*prefixes)) >= combien, (self.p.returncode, self.sorties, self.erreurs)
            time.sleep(0.002)
        raise AssertionError(("pas à temps", self.sorties, self.erreurs))

    def attend_ligne(self, ligne, delai=None):
        """Attend que le banc ait écrit cette ligne."""
        limite = time.time() + (self.patience if delai is None else delai)
        while time.time() < limite:
            if ligne in [sans_instant(x) for x in list(self.sorties)]:
                return
            assert self.p.poll() is None or ligne in [sans_instant(x) for x in list(self.sorties)], (self.p.returncode, self.sorties, self.erreurs)
            time.sleep(0.002)
        raise AssertionError(("pas à temps", ligne, self.sorties, self.erreurs))

    def tout(self):
        return [sans_instant(x) for x in list(self.sorties)]


@pytest.fixture
def lance(banc):
    """Lance le banc ; ce qui tourne encore à la fin de l'essai est arrêté."""
    lances = []

    def lanceur(*args, exe=None, **k):
        lances.append(Rappels(exe or banc, *args, **k))
        return lances[-1]

    yield lanceur
    for i in lances:
        i.tue()


def quitte(i, code=0):
    """Écrit « fin » dans « nom » : son VI de rappel demande « Quitter l'IHM », le diagramme finit ; la page s'en va, et
    le programme s'arrête."""
    regle(i, "v3", "fin")
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == code, (i.sorties, i.erreurs)


# ----------------------------------------------------------------------------------------------------------------------
# Une commande réglée appelle son VI de rappel
# ----------------------------------------------------------------------------------------------------------------------

def verifie_valeurs(lance):
    i = lance(env=VITE)
    regle(i, "v1", True)
    regle(i, "v2", 2.5)
    regle(i, "v3", "Ada")
    regle(i, "g1", 3)
    regle(i, "v1", False)
    assert i.attend_lignes(6) == ["rappel 0 Note marche vrai faux", "rappel 1 Note consigne 2.5 1.5", "rappel 1 Double 5", "rappel 2 Note nom «Ada» «»",
                                  "rappel 3 Note mode 3 0", "rappel 0 Note marche faux vrai"]
    # L'indicateur que le VI de rappel écrit arrive à la page, comme toute valeur.
    i.attend(lambda p: p.valeurs.get("v5") == 5)
    quitte(i)
    assert i.tout() == ["banc : départ", "rappel 0 Note marche vrai faux", "rappel 1 Note consigne 2.5 1.5", "rappel 1 Double 5", "rappel 2 Note nom «Ada» «»",
                        "rappel 3 Note mode 3 0", "rappel 0 Note marche faux vrai", "rappel 2 Note nom «fin» «Ada»", "rendu 7 ouverte", "banc : fin", "perdus 0"]


def test_une_commande_reglee_appelle_son_vi_de_rappel(lance):
    """Chaque valeur que la page règle appelle le VI de rappel de sa commande, avec son nom, sa valeur et celle d'avant,
    relues dans le type de la commande : un booléen, un nombre, un texte, et une variable globale du projet. Une commande
    qui a deux VI de rappel — deux éléments d'une vue la montrent — les appelle tous deux, dans l'ordre de la table."""
    verifie_valeurs(lance)


def verifie_gestes(lance):
    i = lance("--gestes", env=VITE)
    assert i.etat(since=0)["hears"] == {"v1": ["click"], "#d1": ["double"], "v3": ["key"]}
    regle(i, "v1", True)
    assert geste(i, "v1", "click", shown="v1", x=12, y=7) == {"ok": True}
    assert geste(i, "#d1", "double", x=3, y=4) == {"ok": True}
    assert geste(i, "v3", "key", shown="v3", key="Entrée") == {"ok": True}
    assert i.attend_lignes(4, "rappel ", "geste ") == ["rappel 0 Note marche vrai faux", "geste 10 marche clic 12,7 «» true", "geste 11 Texte1 double clic 3,4 «» -", 'geste 12 nom touche 0,0 «Entrée» ""']
    assert geste(i, "#d1", "click", x=1, y=1) == {"ok": False, "error": "rien n'attend ce geste"}
    quitte(i)


def test_un_clic_une_touche_appellent_leur_vi_de_rappel(lance):
    """Un élément dit aussi le VI à appeler quand on y clique, quand on y frappe une touche : une ligne de la table chacun,
    avec sa cible, sa sorte et l'ID de l'élément. La page apprend ces gestes comme ceux d'une structure d'événements ; le
    VI du réglage que fait un clic passe avant celui du clic."""
    verifie_gestes(lance)


def test_une_commande_sans_vi_de_rappel_n_appelle_rien(lance):
    """Une commande qui ne dit aucun VI se règle comme toujours, et rien n'est appelé ; un indicateur ne se règle pas, et
    une valeur refusée (un texte pour un nombre) n'appelle rien non plus."""
    i = lance(env=VITE)
    regle(i, "v6", 4)
    regle(i, "v4", True)
    code, reponse = i.regle("v5", 9)
    assert code == 200 and reponse["ok"] is False and "indicateur" in reponse["error"]
    code, reponse = i.regle("v2", "beaucoup")
    assert code == 200 and reponse["ok"] is False
    regle(i, "v2", 0.5)
    assert i.attend_lignes(2) == ["rappel 1 Note consigne 0.5 1.5", "rappel 1 Double 1"]
    quitte(i)
    assert len(i.lignes()) == 3


def verifie_ordre(lance, combien=300):
    i = lance(env=VITE)
    for k in range(combien):
        regle(i, "v2", k)
        if k % 7 == 0:
            regle(i, "v3", f"n{k}")
    attendus, avant, nom = [], "1.5", ""
    for k in range(combien):
        attendus += [f"rappel 1 Note consigne {k} {avant}", f"rappel 1 Double {2 * k}"]
        avant = str(k)
        if k % 7 == 0:
            attendus.append(f"rappel 2 Note nom «n{k}» «{nom}»")
            nom = f"n{k}"
    assert i.attend_lignes(len(attendus), delai=60) == attendus
    quitte(i)
    assert i.sorties[-1] == "perdus 0"


def test_l_ordre_est_garde_et_rien_n_est_perdu(lance):
    """Trois cents réglages à la suite, de deux commandes : leurs VI de rappel sont appelés pour chacun, dans l'ordre où
    la page les a faits, et chacun reçoit en valeur d'avant la valeur du précédent."""
    verifie_ordre(lance)


def verifie_ecriture_du_diagramme(lance):
    i = lance("--ecrit", env=VITE)
    i.attend(lambda p: p.valeurs.get("v2") == 7.25)
    regle(i, "v2", 1)
    assert i.attend_lignes(2) == ["rappel 1 Note consigne 1 7.25", "rappel 1 Double 2"]
    quitte(i)
    assert len(i.lignes()) == 3              # les deux de « consigne », puis celui de « nom » : rien pour l'écriture du diagramme


def test_ce_que_le_diagramme_ecrit_n_appelle_rien(lance):
    """Le diagramme écrit lui-même une commande : la page le voit, mais aucun VI de rappel n'est appelé — seuls les
    gestes de l'utilisateur en appellent. L'appel suivant reçoit bien cette valeur comme valeur d'avant."""
    verifie_ecriture_du_diagramme(lance)


def verifie_labo(banc, tmp_path):
    e = Labo(banc, tmp_path / "face", values={"v2": 3.5, "v1": True})
    try:
        e.regle("v2", 4)
        e.regle("v3", "fin")
        code, lignes, erreur = e.fin()
    finally:
        e.tue()
    assert code == 0, (lignes, erreur)
    assert [sans_instant(x) for x in lignes] == ["banc : départ", "rappel 1 Note consigne 4 3.5", "rappel 1 Double 8", "rappel 2 Note nom «fin» «»", "rendu 7 ouverte",
                                                 "banc : fin", "perdus 0"]


def test_depuis_la_face_avant_de_l_editeur(banc, tmp_path):
    """Un VI exécuté depuis sa face-avant appelle les mêmes VI de rappel quand l'éditeur règle ses commandes. Les valeurs
    de départ qu'il lui donne (init.json) n'appellent rien : le premier appel pour « consigne » reçoit la valeur de départ
    comme valeur d'avant, et « marche », donnée vraie au départ, n'en fait aucun."""
    verifie_labo(banc, tmp_path)


def verifie_instant(lance):
    i = lance("--lent=500", env=VITE)
    regle(i, "v1", True)
    regle(i, "v1", False)
    i.attend_lignes(2)
    premier, second = (instant(x) for x in i.sorties if x.startswith("rappel 0 "))
    assert 0 <= premier <= second < premier + 300, (premier, second)
    quitte(i)


def test_l_instant_est_celui_du_geste(lance):
    """L'instant que reçoit un VI de rappel est celui du geste, pas celui de l'appel : deux réglages faits coup sur coup,
    pendant que le VI de rappel du premier dure une demi-seconde, portent des instants proches (moins de 300 ms d'écart,
    pour un VI de 500 ms), lisibles sur le compteur du programme (ils croissent)."""
    verifie_instant(lance)


# ----------------------------------------------------------------------------------------------------------------------
# « Quitter l'IHM »
# ----------------------------------------------------------------------------------------------------------------------

def verifie_quitter(lance):
    i = lance("--lent=300", "--encore", env=VITE)
    regle(i, "v3", "fin")
    i.attend_lignes(1)
    regle(i, "v2", 1)                        # pendant que le VI de rappel de « nom » dure : il attend dans la file
    i.attend_ligne("rappel 1 Double 2")
    quitte(i)
    assert i.tout() == ["banc : départ", "rappel 2 Note nom «fin» «»", "rendu 7 ouverte", "rappel 1 Note consigne 1 1.5", "rappel 1 Double 2",
                        "rappel 2 Note nom «fin» «fin»", "rendu 7 ouverte", "banc : fin", "perdus 0"]


def test_quitter_l_ihm_depuis_un_vi_de_rappel(lance):
    """Un VI de rappel demande « Quitter l'IHM » : « Exécuter l'IHM » rend la main dès que ce VI a fini, avec le code
    donné, sans que la fenêtre se ferme. Ce qui attendait dans la file y reste : un second « Exécuter l'IHM » le traite,
    et ne rend la main qu'à la demande suivante — celle d'avant est apprise une fois."""
    verifie_quitter(lance)


def verifie_quitter_d_ailleurs(lance):
    debut = time.perf_counter()
    i = lance("--quitte-apres=400", env=VITE)
    i.attend_ligne("rendu 3 ouverte")
    duree = (time.perf_counter() - debut) * 1000
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == 0
    assert i.tout() == ["banc : départ", "rendu 3 ouverte", "banc : fin", "perdus 0"]
    return duree


def test_quitter_l_ihm_depuis_une_autre_tache(lance):
    """« Quitter l'IHM » demandé par une autre tâche, 400 ms après le départ : « Exécuter l'IHM », qui attendait, rend la
    main avec son code. La fourchette est large vers le haut (le lancement du banc en fait partie, la machine peut être
    chargée) ; vers le bas, elle dit seulement que rien n'a rendu la main avant la demande."""
    duree = verifie_quitter_d_ailleurs(lance)
    assert 350 <= duree < 8000, duree


def test_quitter_avant_d_executer_attend_le_prochain(lance):
    """« Quitter l'IHM » demandé quand personne n'exécute l'IHM n'est pas perdu : le prochain « Exécuter l'IHM » rend la
    main aussitôt, avec ce code. Le suivant attend comme toujours."""
    i = lance("--quitte-avant", "--encore", env=VITE)
    i.attend_ligne("rendu 5 ouverte")
    regle(i, "v2", 2)
    i.attend_ligne("rappel 1 Double 4")
    quitte(i)
    assert i.tout() == ["banc : départ", "rendu 5 ouverte", "rappel 1 Note consigne 2 1.5", "rappel 1 Double 4", "rappel 2 Note nom «fin» «»", "rendu 7 ouverte",
                        "banc : fin", "perdus 0"]


# ----------------------------------------------------------------------------------------------------------------------
# La fenêtre qui se ferme
# ----------------------------------------------------------------------------------------------------------------------

def verifie_fermeture(lance):
    i = lance("--lent=200", env=PRESSE)      # chaque VI de rappel dure : le diagramme a besoin du temps qu'on lui laisse
    regle(i, "v2", 2)
    i.attend_lignes(1)
    regle(i, "v1", True)                     # attend dans la file pendant que le VI de rappel de « consigne » dure
    assert i.au_revoir() == OK
    # Aucune commande d'arrêt : c'est « Exécuter l'IHM » qui laisse au diagramme le temps de finir de lui-même.
    assert i.sortie() == 0
    assert i.tout() == ["banc : départ", "rappel 1 Note consigne 2 1.5", "rappel 1 Double 4", "rappel 0 Note marche vrai faux", "rendu 0 fermée", "banc : fin", "perdus 0"]


def test_fermer_la_fenetre_rend_la_main(lance):
    """L'utilisateur ferme la fenêtre : « Exécuter l'IHM » rend la main, « fenêtre fermée » à vrai et le code 0, après
    avoir appelé les VI de rappel de ce qui attendait déjà ; le diagramme finit de lui-même, sans commande d'arrêt."""
    verifie_fermeture(lance)


def test_un_programme_qui_n_execute_pas_l_ihm_s_arrete_a_la_fermeture(lance):
    """Un programme dont des commandes ont un VI de rappel, mais qui n'a ni « Exécuter l'IHM » ni « Traiter les
    événements » : sa table n'attend pas la fermeture, rien ne dit au diagramme que la fenêtre se ferme, et le programme
    s'arrête sur-le-champ, comme avant."""
    i = lance("--sourd", env=VITE)
    assert i.au_revoir() == OK
    assert i.sortie() == 0
    assert i.sorties == ["banc : départ"]


def verifie_commande_d_arret(lance):
    i = lance("--arret", "--rappel-stop", env=PRESSE)
    assert i.au_revoir() == OK
    assert i.sortie() == 0
    assert i.tout() == ["banc : départ", "rappel 4 Note stop vrai faux", "rendu 0 fermée", "banc : fin", "perdus 0"]


def test_la_commande_d_arret_que_la_fermeture_presse_appelle_son_vi_de_rappel(lance):
    """La commande d'arrêt de l'IHM, que la fermeture de la fenêtre met à vrai, est pressée pour l'utilisateur : son VI de
    rappel est appelé, avant que « Exécuter l'IHM » n'apprenne la fermeture."""
    verifie_commande_d_arret(lance)


# ----------------------------------------------------------------------------------------------------------------------
# « Traiter les événements »
# ----------------------------------------------------------------------------------------------------------------------

def verifie_traiter(lance):
    i = lance("--traiter=20", "--encore", env=VITE)
    i.attend(lambda p: p.valeurs.get("v5") == 0)
    time.sleep(0.3)                          # la boucle du diagramme tourne : plusieurs tours passent sans rien à traiter
    regle(i, "v2", 3)
    regle(i, "g1", 2)
    assert i.attend_lignes(3) == ["rappel 1 Note consigne 3 1.5", "rappel 1 Double 6", "rappel 3 Note mode 2 0"]
    quitte(i)
    assert i.tout() == ["banc : départ", "rappel 1 Note consigne 3 1.5", "rappel 1 Double 6", "rappel 3 Note mode 2 0", "rappel 2 Note nom «fin» «»", "rendu 7 ouverte",
                        "tours plusieurs", "ensuite faux 0 ouverte", "banc : fin", "perdus 0"]


def test_traiter_les_evenements(lance):
    """Un diagramme qui tourne dans sa propre boucle y pose « Traiter les événements » : chaque appel traite ce qui
    attend et rend la main sans attendre — plusieurs tours passent en 300 ms sans rien à traiter. « Quitter l'IHM » demandé
    par un VI de rappel rend « quitter » vrai, avec le code, une fois : le tour suivant ne le redit pas."""
    verifie_traiter(lance)


def verifie_traiter_la_fermeture(lance):
    i = lance("--traiter=20", "--encore", env=PRESSE)
    regle(i, "v2", 3)
    i.attend_lignes(2)
    assert i.au_revoir() == OK
    assert i.sortie() == 0
    assert i.tout() == ["banc : départ", "rappel 1 Note consigne 3 1.5", "rappel 1 Double 6", "rendu 0 fermée", "tours plusieurs", "ensuite vrai 0 fermée", "banc : fin",
                        "perdus 0"]


def test_traiter_les_evenements_apprend_la_fermeture(lance):
    """La fenêtre fermée, « Traiter les événements » rend « quitter » et « fenêtre fermée » vrais, à ce tour et aux
    suivants : une fenêtre fermée le reste."""
    verifie_traiter_la_fermeture(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Le bouton armé
# ----------------------------------------------------------------------------------------------------------------------

def verifie_bouton_arme(lance):
    i = lance("--lent=600", env=VITE)
    assert i.arme("v1")[1]["ok"] is True
    assert i.attend_lignes(1) == ["rappel 0 Note marche vrai faux"]
    # Pendant que son VI de rappel dure, le bouton reste enfoncé ; quand il a fini, il retombe sans que le VI l'ait lu.
    i.etat(since=0)
    assert i.valeurs["v1"] is True
    i.attend(lambda p: p.valeurs["v1"] is False, delai=10)
    # Il se presse de nouveau, et appelle de nouveau son VI de rappel.
    assert i.arme("v1")[1]["ok"] is True
    assert i.attend_lignes(2)[1] == "rappel 0 Note marche vrai faux"
    i.attend(lambda p: p.valeurs["v1"] is False, delai=10)
    quitte(i)


def test_un_bouton_arme_retombe_quand_son_vi_de_rappel_a_fini(lance):
    """Un bouton armé pressé appelle son VI de rappel, avec la valeur vraie. Il reste enfoncé tant que ce VI dure, et
    retombe quand il a fini, qu'il l'ait lu ou non."""
    verifie_bouton_arme(lance)


def test_un_bouton_arme_lu_dans_son_vi_de_rappel_s_y_lit_vrai(lance):
    """Le VI de rappel peut aussi lire le bouton — une variable globale du projet que l'IHM montre, par exemple : il s'y
    lit vrai, une fois, et retombe aussitôt."""
    i = lance("--lire", env=VITE)
    assert i.arme("v1")[1]["ok"] is True
    assert i.attend_lignes(1) == ["rappel 0 Note marche vrai faux lu:vrai"]
    i.attend(lambda p: p.valeurs["v1"] is False, delai=10)
    quitte(i)


# ----------------------------------------------------------------------------------------------------------------------
# Dans un VI de rappel ; un seul fil à la fois
# ----------------------------------------------------------------------------------------------------------------------

def verifie_traiter_dans_un_rappel(lance):
    i = lance("--lent=400", env=VITE)
    regle(i, "v3", "traiter")
    i.attend_lignes(1)
    regle(i, "v2", 5)                        # attend dans la file quand le VI de rappel de « nom » appelle « Traiter les événements »
    i.attend_ligne("rappel 1 Double 10")
    quitte(i)
    assert i.tout() == ["banc : départ", "rappel 2 Note nom «traiter» «»", "imbriqué faux", "rappel 1 Note consigne 5 1.5", "rappel 1 Double 10",
                        "rappel 2 Note nom «fin» «traiter»", "rendu 7 ouverte", "banc : fin", "perdus 0"]


def test_dans_un_vi_de_rappel_traiter_les_evenements_ne_traite_rien(lance):
    """Un VI de rappel qui appelle « Traiter les événements » n'en appelle aucun autre : ce qui attend dans la file y reste
    jusqu'à ce qu'il ait fini, et l'appel rend faux. Un VI de rappel n'est jamais appelé pendant qu'un autre s'exécute."""
    verifie_traiter_dans_un_rappel(lance)


def verifie_executer_dans_un_rappel(lance):
    i = lance("--encore", env=VITE)
    regle(i, "v3", "executer")
    i.attend_ligne("ensuite faux 0 ouverte")
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == 1                 # le code de sortie d'un programme qu'une erreur arrête
    lignes = i.tout()
    assert lignes[:2] == ["banc : départ", "rappel 2 Note nom «executer» «»"] and lignes[3:] == ["ensuite faux 0 ouverte", "banc : fin", "perdus 0"], lignes
    assert lignes[2].startswith("banc : erreur 1 Erreur -21 : « Exécuter l'IHM » est appelé depuis un VI de rappel, alors que l'IHM est déjà exécutée"), lignes[2]
    assert lignes[2].endswith("(banc, VI « Note »)"), lignes[2]


def test_dans_un_vi_de_rappel_executer_l_ihm_est_une_erreur(lance):
    """Un VI de rappel qui appelle « Exécuter l'IHM » lève l'erreur −21, qui dit pourquoi et d'où : c'est l'IHM en cours
    d'exécution qui l'appelle, il attendrait son propre tour pour toujours. L'erreur remonte au diagramme par « Exécuter
    l'IHM », qui rend son tour : le diagramme peut encore traiter les événements."""
    verifie_executer_dans_un_rappel(lance)


def verifie_erreur(lance):
    i = lance("--encore", env=VITE)
    regle(i, "v3", "erreur")
    i.attend_ligne("ensuite faux 0 ouverte")
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == 1
    assert i.tout() == ["banc : départ", "rappel 2 Note nom «erreur» «»", "banc : erreur 1 Erreur 12 : le VI de rappel a levé une erreur (banc, VI « Note »)", "ensuite faux 0 ouverte",
                        "banc : fin", "perdus 0"]


def test_une_erreur_levee_par_un_vi_de_rappel_remonte_au_diagramme(lance):
    """Une erreur qu'un VI de rappel lève sans l'attraper sort par « Exécuter l'IHM », comme celle d'un sous-VI sort par
    son appel : le diagramme l'attrape, ou le programme s'arrête en la montrant."""
    verifie_erreur(lance)


def le_diagramme_execute(i):
    """Attend que le diagramme ait le tour, et rend les appels faits jusque-là, dont la valeur de « mode » est le nombre. Le
    banc dit « banc : exécute » juste avant d'exécuter l'IHM : sur un poste chargé, un geste arrive parfois entre les
    deux, et la tâche qui scrute le prend, comme elle le doit. On règle donc « mode » jusqu'à ce que le diagramme en
    traite un : à partir de là, tout est pour lui."""
    i.attend_ligne("banc : exécute")
    limite = time.time() + i.patience
    appels = []
    while time.time() < limite:
        regle(i, "g1", len(appels) + 1)
        appels = i.attend_lignes(len(appels) + 1)
        if appels[-1].endswith("fil:principal"):
            return appels
    raise AssertionError(("le diagramme n'a jamais le tour", i.sorties, i.erreurs))


def verifie_un_seul_fil(lance):
    i = lance("--scrute=2", "--tard=0", "--lent=60", "--fils", env=VITE)
    attendus = le_diagramme_execute(i)
    n = len(attendus)
    for k in range(n, n + 8):
        regle(i, "g1", k + 1)
    attendus = attendus + [f"rappel 3 Note mode {k + 1} {k} fil:principal" for k in range(n, n + 8)]
    assert i.attend_lignes(n + 8) == attendus
    quitte(i)
    assert i.tout() == ["banc : départ", "banc : exécute", *attendus, "rappel 2 Note nom «fin» «» fil:principal", "rendu 7 ouverte", "scrute oui 0", "banc : fin", "perdus 0"]


def test_un_seul_fil_execute_l_ihm(lance):
    """Pendant que le diagramme exécute l'IHM, une autre tâche appelle « Traiter les événements » toutes les deux
    millisecondes : elle ne traite rien, ne prend aucun événement — tous les VI de rappel sont appelés par le fil qui
    exécute l'IHM, dans l'ordre — et n'apprend pas le « Quitter l'IHM » qui ne lui est pas destiné."""
    verifie_un_seul_fil(lance)


def verifie_executer_passe_avant(lance):
    i = lance("--scrute=0", "--tard=150", "--fils", env=VITE)
    attendus = le_diagramme_execute(i)
    n = len(attendus)
    for k in range(n, n + 5):
        regle(i, "g1", k + 1)
    attendus = attendus + [f"rappel 3 Note mode {k + 1} {k} fil:principal" for k in range(n, n + 5)]
    assert i.attend_lignes(n + 5) == attendus
    quitte(i)
    assert i.tout() == ["banc : départ", "banc : exécute", *attendus, "rappel 2 Note nom «fin» «» fil:principal", "rendu 7 ouverte", "scrute oui 0", "banc : fin", "perdus 0"]


def test_qui_execute_l_ihm_passe_avant_qui_scrute(lance):
    """Une tâche appelle « Traiter les événements » sans relâche, et a donc le tour à tout instant, ou presque. Le diagramme
    exécute l'IHM 150 ms plus tard : il a le tour dès qu'il le demande, et c'est lui qui appelle ensuite tous les VI de
    rappel. Sans cette préséance, la tâche qui scrute reprendrait le tour avant lui à chaque fois, et il attendrait sans
    fin (c'est ThreadSanitizer, en ralentissant les fils, qui l'a montré)."""
    verifie_executer_passe_avant(lance)


def verifie_qui_scrute_cede(lance):
    i = lance("--scrute=2", "--tard=800", "--lent=1200", "--fils", env=VITE)
    regle(i, "g1", 1)                        # le diagramme n'exécute pas encore l'IHM : c'est la tâche qui scrute qui le traite
    regle(i, "g1", 2)                        # attend dans la file pendant que le VI de rappel du premier dure
    i.attend_ligne("banc : exécute")         # le diagramme vient exécuter l'IHM, et attend son tour
    assert i.attend_lignes(2) == ["rappel 3 Note mode 1 0 fil:second", "rappel 3 Note mode 2 1 fil:principal"]
    quitte(i)
    assert i.tout() == ["banc : départ", "rappel 3 Note mode 1 0 fil:second", "banc : exécute", "rappel 3 Note mode 2 1 fil:principal",
                        "rappel 2 Note nom «fin» «» fil:principal", "rendu 7 ouverte", "scrute oui 0", "banc : fin", "perdus 0"]


def test_qui_scrute_cede_le_tour_entre_deux_evenements(lance):
    """Une tâche qui scrute traite un événement, dont le VI de rappel dure 1,2 s ; un second attend dans la file. Le
    diagramme vient exécuter l'IHM pendant ce temps (800 ms après le départ : les deux réglages partent dès le départ, et
    ont cette marge pour arriver avant lui). La tâche qui scrute finit son VI de rappel et lui laisse le tour : c'est le
    diagramme qui traite le second événement, et tous les suivants."""
    verifie_qui_scrute_cede(lance)


def verifie_quitter_va_a_qui_execute(lance):
    i = lance("--scrute=2", "--tard=800", "--lent=1200", "--fils", env=VITE)
    regle(i, "v3", "fin")                    # traité par la tâche qui scrute ; le diagramme vient exécuter l'IHM pendant ce temps
    i.attend_ligne("rendu 7 ouverte")
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == 0
    assert i.tout() == ["banc : départ", "rappel 2 Note nom «fin» «» fil:second", "banc : exécute", "rendu 7 ouverte", "scrute oui 0", "banc : fin", "perdus 0"]


def test_quitter_l_ihm_va_a_qui_l_execute(lance):
    """« Quitter l'IHM » demandé par un VI de rappel qu'une tâche qui scrute a appelé, pendant que le diagramme attend son
    tour pour exécuter l'IHM : c'est « Exécuter l'IHM » qui l'apprend et rend la main, pas « Traiter les événements », qui
    rend faux."""
    verifie_quitter_va_a_qui_execute(lance)


def verifie_attendu(lance):
    i = lance("--attendu", env=VITE)
    i.attend_ligne("libre faux")
    quitte(i)
    assert i.tout() == ["banc : départ", "attendu faux", "rappel 3 Note mode 41 0", "libre faux", "rappel 2 Note nom «fin» «»", "rendu 7 ouverte", "banc : fin", "perdus 0"]


def test_traiter_les_evenements_laisse_le_tour_a_qui_l_attend(lance):
    """La règle elle-même, que l'essai d'avant ne peut pas montrer à coup sûr : tant qu'une tâche attend le tour pour
    exécuter l'IHM, « Traiter les événements » ne traite rien, même si le tour est libre à cet instant et qu'un événement
    attend. Le banc pose cet état lui-même (aucun fil ne le tient assez longtemps pour qu'on le voie du dehors) : le
    réglage de « mode » n'appelle son VI de rappel qu'au second « Traiter les événements », quand plus personne n'attend."""
    verifie_attendu(lance)


def verifie_second(lance):
    i = lance("--second", "--fils", env=VITE)
    regle(i, "v2", 1)
    i.attend_ligne("rappel 1 Double 2")
    time.sleep(0.4)                          # la seconde tâche a demandé son tour (150 ms après le départ), et l'attend
    regle(i, "v3", "fin")
    i.attend_ligne("rendu 7 ouverte")
    regle(i, "v2", 2)                        # le diagramme a rendu le tour : c'est la seconde tâche qui exécute l'IHM
    i.attend_ligne("rappel 1 Double 4")
    quitte(i)
    assert i.tout() == ["banc : départ", "rappel 1 Note consigne 1 1.5 fil:principal", "rappel 1 Double 2", "rappel 2 Note nom «fin» «» fil:principal", "rendu 7 ouverte",
                        "rappel 1 Note consigne 2 1 fil:second", "rappel 1 Double 4", "rappel 2 Note nom «fin» «fin» fil:second", "second : rendu 7 ouverte", "banc : fin",
                        "perdus 0"]


def test_un_second_executer_l_ihm_attend_son_tour(lance):
    """Deux tâches exécutent l'IHM : la seconde attend que la première ait rendu la main, puis c'est elle qui appelle les
    VI de rappel, jusqu'au « Quitter l'IHM » suivant."""
    verifie_second(lance)


def verifie_second_arrete(lance):
    i = lance("--second-arret=500", "--scrute=2", "--lent=60", "--fils", env=VITE)
    i.attend_ligne("second : rendu 0 ouverte")
    for k in range(5):                       # le tour est resté au diagramme : la tâche qui scrute ne prend rien
        regle(i, "g1", k + 1)
    attendus = [f"rappel 3 Note mode {k + 1} {k} fil:principal" for k in range(5)]
    assert i.attend_lignes(5) == attendus
    quitte(i)
    assert i.tout() == ["banc : départ", "second : rendu 0 ouverte", *attendus, "rappel 2 Note nom «fin» «» fil:principal", "rendu 7 ouverte", "scrute oui 0", "banc : fin",
                        "perdus 0"]


def test_une_tache_qui_attend_son_tour_entend_l_arret(lance):
    """Une tâche qui attend son tour pour exécuter l'IHM, et qu'on prie de s'arrêter : elle y renonce, sans attendre que
    l'autre ait rendu la main, et sans le lui prendre — le diagramme, qui exécute l'IHM, appelle encore seul tous les VI de
    rappel, pendant qu'une troisième tâche scrute."""
    verifie_second_arrete(lance)


def verifie_tache(lance):
    i = lance("--tache=500", env=VITE)
    regle(i, "v2", 8)
    i.attend_ligne("rappel 1 Double 16")
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == 0
    assert i.tout() == ["banc : départ", "rappel 1 Note consigne 8 1.5", "rappel 1 Double 16", "rendu 0 ouverte", "banc : la tâche a fini", "banc : fin", "perdus 0"]


def test_dans_une_tache_l_arret_demande_rend_la_main(lance):
    """« Exécuter l'IHM » dans une tâche qui a un jeton d'arrêt : il appelle les VI de rappel comme ailleurs, et rend la
    main quand l'arrêt est demandé, sans « Quitter l'IHM » ni fenêtre fermée."""
    verifie_tache(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Une structure d'événements à côté, la file, un programme sans table, sans fenêtre
# ----------------------------------------------------------------------------------------------------------------------

def verifie_structure(lance):
    i = lance("--structure", env=VITE)
    regle(i, "v1", True)
    assert i.attend_lignes(1) == ["rappel 0 Note marche vrai faux"]
    assert i.attend_lignes(1, "ev ") == ["ev marche vrai"]
    regle(i, "v2", 3)                        # la structure n'attend pas « consigne »
    i.attend_ligne("rappel 1 Double 6")
    quitte(i)
    assert len(i.lignes("ev ")) == 1


def test_une_structure_d_evenements_et_un_vi_de_rappel_ont_chacun_leur_exemplaire(lance):
    """Une structure d'événements attend la commande qui a aussi un VI de rappel : la structure reçoit son événement, et
    le VI est appelé. Ce que la structure n'attend pas ne va qu'aux VI de rappel."""
    verifie_structure(lance)


def verifie_file_pleine(lance):
    i = lance("--file=5", "--lent=900", env=VITE)
    regle(i, "g1", 100)
    i.attend_lignes(1)
    for k in range(1, 21):                   # pendant que le VI de rappel du premier dure : la file n'en garde que cinq
        regle(i, "g1", k)
    assert i.attend_lignes(6, delai=30) == ["rappel 3 Note mode 100 0"] + [f"rappel 3 Note mode {k} {k - 1}" for k in range(16, 21)]
    quitte(i)
    assert i.sorties[-1] == "perdus 15"


def test_une_file_pleine_efface_les_plus_anciens(lance):
    """La file des VI de rappel est bornée comme celle d'une structure : pleine, elle efface son plus ancien événement pour
    garder le nouveau, et les compte. Vingt réglages pendant qu'un VI de rappel dure, pour une file de cinq : les cinq
    derniers restent."""
    verifie_file_pleine(lance)


def verifie_sans_table(lance):
    i = lance("--sans-table", env=PRESSE)
    regle(i, "v2", 3)
    regle(i, "v1", True)
    assert i.tourne(0.4)                     # « Exécuter l'IHM » attend, sans rien à appeler
    assert i.au_revoir() == OK
    assert i.sortie() == 0
    assert i.tout() == ["banc : départ", "rendu 0 fermée", "banc : fin", "perdus 0"]


def test_sans_vi_de_rappel_executer_l_ihm_attend_la_fermeture(lance):
    """Un programme dont aucune commande n'a de VI de rappel peut quand même exécuter son IHM : le bloc attend que la
    fenêtre soit fermée, ou qu'on demande « Quitter l'IHM », et le diagramme a le temps de finir."""
    verifie_sans_table(lance)
    i = lance("--sans-table", "--quitte-apres=200", env=VITE)
    i.attend_ligne("rendu 3 ouverte")
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == 0


def verifie_sans_fenetre(banc, delai=20):
    for options, attendues in ((["--sans-fenetre"], ["banc : départ", "rendu 0 fermée", "banc : fin", "perdus 0"]),
                               (["--sans-fenetre", "--sourd"], ["banc : départ", "rendu 0 fermée", "banc : fin", "perdus 0"]),
                               (["--sans-fenetre", "--sans-table"], ["banc : départ", "rendu 0 fermée", "banc : fin", "perdus 0"]),
                               (["--sans-fenetre", "--traiter=10", "--encore"],
                                ["banc : départ", "rendu 0 fermée", "tours un", "ensuite vrai 0 fermée", "banc : fin", "perdus 0"])):
        try:
            r = subprocess.run([banc, *options], capture_output=True, text=True, timeout=delai)
        except subprocess.TimeoutExpired:
            raise AssertionError(("le banc ne finit pas", options))
        assert (r.returncode, r.stdout.splitlines()) == (0, attendues), (options, r.stdout, r.stderr)


def test_un_programme_sans_fenetre(banc):
    """Sans fenêtre, rien ne viendra : « Exécuter l'IHM » rend la main aussitôt, « fenêtre fermée » à vrai — que sa table
    attende la fermeture ou non, qu'il y ait une table ou non —, et « Traiter les événements » dit de même qu'il faut
    finir, à chaque tour."""
    verifie_sans_fenetre(banc)


# ----------------------------------------------------------------------------------------------------------------------
# Les fautes posées, les sanitizers
# ----------------------------------------------------------------------------------------------------------------------

EXECUTER = "        const int kind = table.port().wait(20, event);\n        if (kind == fl::panel::kEventValue || fl::panel::isGesture(kind)) table.call(std::move(event));\n"
TRAITER = "        const int kind = table.port().wait(0, event);\n        if (kind == fl::panel::kEventValue || fl::panel::isGesture(kind)) table.call(std::move(event));\n"
FERME = "        else if (kind == fl::panel::kEventClosed || table.port().stranded()) events_detail::UiTurn::shut();\n"
# « Traiter les événements » prend le tour pour chaque événement ; la faute : une fois pour tout ce qui attend.
UN_TOUR = ("    for (;;) {\n"
           "        // Un tour par événement. Pris — par un autre fil, ou par celui-ci, qui est alors dans un VI de rappel —, ou attendu\n"
           "        // par un fil qui vient exécuter l'IHM : la suite est pour lui, « Quitter l'IHM » compris.\n"
           "        const events_detail::UiTurn turn(false, StopToken());\n        if (!turn.taken()) return false;\n")
TOUT_D_UN_TOUR = "    const events_detail::UiTurn turn(false, StopToken());\n    if (!turn.taken()) return false;\n    for (;;) {\n"

FAUTES = [
    ("le VI de rappel d'une autre commande est appelé", "if (rows_[static_cast<std::size_t>(row)].call) rows_[static_cast<std::size_t>(row)].call(taken);",
     "if (rows_[0].call) rows_[0].call(taken);", verifie_valeurs),
    ("le bouton armé ne retombe pas", "        const EventTaken taken(std::move(event));\n", "        const EventTaken& taken = *new EventTaken(std::move(event));\n", verifie_bouton_arme),
    ("un geste est attendu comme un réglage", "out.push_back({static_cast<int>(k), rows[k].kind, ", "out.push_back({static_cast<int>(k), kEventValue, ", verifie_gestes),
    ("l'ID de l'élément n'arrive pas à son VI de rappel", 'false, rows[k].source ? rows[k].source : ""});', 'false, ""});', verifie_gestes),
    ("l'instant est celui où le VI de rappel est appelé", "(event_.at - events_detail::tick_origin)", "(std::chrono::steady_clock::now() - events_detail::tick_origin)", verifie_instant),
    ("« Quitter l'IHM » n'est pas appris", "        if (!u.quit) return closed;\n", "        if (true) return closed;\n", verifie_quitter),
    ("« Quitter l'IHM » est appris deux fois", "        u.quit = false;\n        code = u.code;\n", "        code = u.code;\n", verifie_quitter),
    ("le code de « Quitter l'IHM » est perdu", "    u.quit = true;\n    u.code = code;\n", "    u.quit = true;\n", verifie_quitter),
    ("« Quitter l'IHM » d'une autre tâche attend un geste", EXECUTER, EXECUTER.replace("wait(20, event)", "wait(-1, event)"), verifie_quitter_d_ailleurs),
    ("la fermeture ne rend pas la main", EXECUTER + FERME, EXECUTER + FERME.replace("kind == fl::panel::kEventClosed || ", ""), verifie_fermeture),
    ("sans fenêtre, « Exécuter l'IHM » attend pour toujours", EXECUTER + FERME, EXECUTER + FERME.replace(" || table.port().stranded()", ""), "sans fenêtre"),
    ("« Traiter les événements » attend", TRAITER, TRAITER.replace("wait(0, event)", "wait(20000, event)"), verifie_traiter),
    ("« Traiter les événements » n'apprend pas la fermeture", TRAITER + FERME, TRAITER + FERME.replace("kind == fl::panel::kEventClosed || ", ""),
     verifie_traiter_la_fermeture),
    ("la table vide n'attend pas la fermeture", "new Callbacks({}, true);", "new Callbacks({}, false);", verifie_sans_table),
    ("le tour pris n'est pas marqué : deux fils exécutent l'IHM à la fois", "        u.busy = true;\n        taken_ = true;\n", "        taken_ = true;\n", verifie_un_seul_fil),
    ("dans un VI de rappel, « Traiter les événements » attend son propre tour", "        if (!wait && (u.busy || u.waiting > 0)) return;\n", "", verifie_traiter_dans_un_rappel),
    ("le second « Exécuter l'IHM » renonce au lieu d'attendre", "const events_detail::UiTurn turn(true, stop);", "const events_detail::UiTurn turn(false, stop);", verifie_second),
    ("un VI de rappel traite les événements qui attendent", "const events_detail::UiTurn turn(false, StopToken());",
     "struct { bool taken() const { return true; } } turn;", verifie_traiter_dans_un_rappel),
    ("le tour n'est pas rendu", "            u.busy = false;\n", "", verifie_quitter),
    ("le fil qui a rendu le tour se croit encore dans un VI de rappel", "        ui_inside() = false;\n", "", verifie_quitter),
    ("dans un VI de rappel, « Exécuter l'IHM » attend son propre tour", "    if (events_detail::ui_inside())\n        throw Error(kUiError,", "    if (false)\n        throw Error(kUiError,",
     verifie_executer_dans_un_rappel),
    ("l'arrêt demandé à la tâche n'est pas entendu", "        if (stop.valid() && stop.requested()) return 0;\n", "", verifie_tache),
    ("une tâche qui attend son tour n'entend pas l'arrêt", "while (u.busy && !(stop.valid() && stop.requested()))", "while (u.busy)", verifie_second_arrete),
    ("une tâche priée de s'arrêter prend le tour d'un autre", "        if (u.busy) return;\n", "", verifie_second_arrete),
    ("« Traiter les événements » passe devant qui attend d'exécuter l'IHM", "if (!wait && (u.busy || u.waiting > 0)) return;", "if (!wait && u.busy) return;", verifie_attendu),
    ("qui a eu son tour est toujours compté parmi ceux qui l'attendent", "        --u.waiting;\n", "", verifie_traiter),
    ("qui scrute garde le tour d'un événement au suivant", UN_TOUR, TOUT_D_UN_TOUR, verifie_qui_scrute_cede),
    ("qui scrute apprend le « Quitter l'IHM » destiné à qui vient exécuter l'IHM", UN_TOUR, TOUT_D_UN_TOUR, verifie_quitter_va_a_qui_execute),
]


@pytest.mark.parametrize("nom,ancre,remplace,verification", FAUTES, ids=[f[0] for f in FAUTES])
def test_les_essais_voient_les_fautes(tmp_path, lance, nom, ancre, remplace, verification):
    """Chaque faute change un texte de resources/fl_events.h, qui s'y trouve exactement une fois ; la vérification nommée
    doit la voir."""
    with open(RUNTIME, encoding="utf-8") as f:
        source = f.read()
    assert source.count(ancre) == 1, (nom, source.count(ancre))
    # Une copie du runtime, où le fichier fautif remplace le bon : un en-tête en inclut un autre du même dossier, et
    # c'est la copie entière qu'il faut pour que tous prennent le fautif.
    d = tmp_path / "src"
    d.mkdir()
    for fichier_du_runtime in os.listdir(RESOURCES):
        if fichier_du_runtime.endswith((".h", ".cpp")):
            shutil.copyfile(os.path.join(RESOURCES, fichier_du_runtime), d / fichier_du_runtime)
    (d / "fl_events.h").write_text(source.replace(ancre, remplace), encoding="utf-8")
    mutant = compile_(tmp_path, "mutant", "-O0", racine=str(d))

    def lanceur(*args, **k):
        return lance(*args, exe=mutant, patience=5, **k)

    with pytest.raises((AssertionError, OSError, ValueError, KeyError, pytest.fail.Exception)):
        if verification == "sans fenêtre":
            verifie_sans_fenetre(mutant, delai=5)
        else:
            verification(lanceur)


def test_sous_asan_et_ubsan(banc_asan, tmp_path):
    """Les mêmes scénarios, le banc compilé avec ASan et UBSan : aucune erreur de mémoire ni comportement indéfini, dans
    la table comme dans les fils du serveur qui remplissent sa file."""
    lances = []

    def lanceur(*args, **k):
        lances.append(Rappels(banc_asan, *args, **k))
        return lances[-1]

    try:
        verifie_valeurs(lanceur)
        verifie_gestes(lanceur)
        verifie_ordre(lanceur, combien=80)
        verifie_quitter(lanceur)
        verifie_quitter_d_ailleurs(lanceur)
        verifie_fermeture(lanceur)
        verifie_commande_d_arret(lanceur)
        verifie_traiter(lanceur)
        verifie_traiter_la_fermeture(lanceur)
        verifie_bouton_arme(lanceur)
        verifie_traiter_dans_un_rappel(lanceur)
        verifie_executer_dans_un_rappel(lanceur)
        verifie_erreur(lanceur)
        verifie_un_seul_fil(lanceur)
        verifie_executer_passe_avant(lanceur)
        verifie_qui_scrute_cede(lanceur)
        verifie_quitter_va_a_qui_execute(lanceur)
        verifie_attendu(lanceur)
        verifie_second(lanceur)
        verifie_second_arrete(lanceur)
        verifie_tache(lanceur)
        verifie_structure(lanceur)
        verifie_file_pleine(lanceur)
        verifie_sans_table(lanceur)
        verifie_labo(banc_asan, tmp_path)
    finally:
        for i in lances:
            i.tue()
    for i in lances:
        assert not [x for x in i.erreurs if "Sanitizer" in x or "runtime error" in x], i.erreurs


def test_sous_tsan(banc_tsan):
    """Les scénarios où plusieurs fils se disputent le tour, le banc compilé avec ThreadSanitizer : aucune course entre
    le fil qui exécute l'IHM, ceux qui scrutent ou attendent, et ceux du serveur qui remplissent la file. Il ralentit
    assez les fils pour changer qui arrive le premier : c'est lui qui a montré qu'une tâche qui scrute pouvait priver du
    tour celle qui exécute l'IHM."""
    lances = []

    def lanceur(*args, **k):
        lances.append(Rappels(banc_tsan, *args, **k))
        return lances[-1]

    try:
        verifie_valeurs(lanceur)
        verifie_quitter(lanceur)
        verifie_quitter_d_ailleurs(lanceur)
        verifie_fermeture(lanceur)
        verifie_traiter(lanceur)
        verifie_un_seul_fil(lanceur)
        verifie_executer_passe_avant(lanceur)
        verifie_qui_scrute_cede(lanceur)
        verifie_quitter_va_a_qui_execute(lanceur)
        verifie_attendu(lanceur)
        verifie_second(lanceur)
        verifie_second_arrete(lanceur)
        verifie_tache(lanceur)
        verifie_structure(lanceur)
        verifie_traiter_dans_un_rappel(lanceur)
        verifie_erreur(lanceur)
    finally:
        for i in lances:
            i.tue()
    for i in lances:
        assert not [x for x in i.erreurs if "Sanitizer" in x], i.erreurs
