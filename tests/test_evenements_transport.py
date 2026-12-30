"""Les événements de l'IHM, au plus près (après la 0.62) : ce que resources/panel_events.h et resources/fl_events.h font des gestes
de l'utilisateur, par le banc tests/banc_evenements.cpp, un petit programme fait comme le code généré d'un VI dont le
diagramme est une boucle autour d'une structure d'événements. Les essais jouent la page.

Ce que le diagramme reçoit : une valeur réglée par la page, avec celle d'avant et l'instant du geste ; dans l'ordre, sans
perte ; rien pour ce qu'il écrit lui-même, ni pour les valeurs de départ ; un bouton armé qui retombe quand son cadre a
fini ; « ne garder que le dernier » ; la file pleine ; deux structures ; un clic, une touche, le clavier qui vient ou s'en
va ; la fermeture de la fenêtre, avec ou sans commande d'arrêt ; le délai ; un programme sans fenêtre ; une tâche priée de
s'arrêter. Puis des fautes posées dans les sources, que ces essais doivent voir, et le tout sous ASan et UBSan.

    python3 -m pytest tests/test_evenements_transport.py
"""
import http.client
import json
import os
import re
import shutil
import statistics
import subprocess
import time

import pytest

from harness import ROOT
from test_ihm_transport import ASAN, Ihm, VITE, WARNINGS

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
BANC = os.path.join(HERE, "banc_evenements.cpp")
TRANSPORT = os.path.join(RESOURCES, "panel_transport.cpp")
JETON = "0123456789abcdef0123456789abcdef"


def compile_(d, name, *flags, racine=RESOURCES):
    """Le banc, compilé avec le runtime du dossier « racine » : celui du dépôt, ou une copie où une faute est posée."""
    exe = os.path.join(str(d), name)
    sources = [os.path.join(racine, x) for x in ("panel_transport.cpp", "link_transport.cpp", "ihm_transport.cpp")]
    r = subprocess.run(["g++", "-std=c++17", *flags, "-I", racine, "-o", exe, BANC, *sources, "-pthread"], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_evenements"), "banc_evenements", "-O1", *WARNINGS)


@pytest.fixture(scope="module")
def banc_asan(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_evenements_asan"), "banc_evenements_asan", *ASAN)


class Page(Ihm):
    """Le banc lancé, la page que l'essai joue, et les événements que le diagramme dit avoir pris."""

    def evenements(self, prefixe="ev "):
        return [ligne for ligne in list(self.sorties) if ligne.startswith(prefixe)]

    def attend_evenements(self, combien, delai=15, prefixe="ev "):
        """Les « combien » premiers événements pris, sans leur instant."""
        limite = time.time() + delai
        while time.time() < limite:
            pris = self.evenements(prefixe)
            if len(pris) >= combien:
                return [sans_instant(ligne) for ligne in pris[:combien]]
            assert self.p.poll() is None or len(self.evenements(prefixe)) >= combien, (self.p.returncode, self.sorties, self.erreurs)
            time.sleep(0.002)
        raise AssertionError(("pas à temps", self.sorties, self.erreurs))

    def arme(self, ident, tenu=False):
        """Un bouton armé que l'on presse."""
        corps = {"id": ident, "value": True, "latch": True}
        if tenu:
            corps["held"] = True
        return self.demande("POST", f"/set?t={self.jeton}", corps)


def sans_instant(ligne):
    """« ev 0 marche vrai faux 1234 » sans son instant ; ce qui suit l'instant (« lu:vrai ») reste."""
    return re.sub(r" -?\d+( lu:\w+)?$", r"\1", ligne) if ligne.startswith(("ev ", "geste ", "case ")) else ligne


def instant(ligne):
    return int(re.search(r" (-?\d+)(?: lu:\w+)?$", ligne).group(1))


@pytest.fixture
def lance(banc):
    """Lance le banc ; ce qui tourne encore à la fin de l'essai est arrêté."""
    lances = []

    def lanceur(*args, exe=None, **k):
        lances.append(Page(exe or banc, *args, **k))
        return lances[-1]

    yield lanceur
    for i in lances:
        i.tue()


OK = (200, {"ok": True})


def regle(i, ident, valeur):
    code, reponse = i.regle(ident, valeur)
    assert code == 200 and reponse["ok"] is True, (code, reponse)


def arrete(i, code=0):
    """Presse « stop » : le diagramme sort de sa boucle ; la page s'en va, et le programme finit."""
    regle(i, "v4", True)
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == code, (i.sorties, i.erreurs)


# ----------------------------------------------------------------------------------------------------------------------
# « Valeur changée »
# ----------------------------------------------------------------------------------------------------------------------

def verifie_valeurs(lance):
    i = lance(env=VITE)
    regle(i, "v1", True)
    regle(i, "v2", 2.5)
    regle(i, "v3", "Ada")
    regle(i, "g1", 3)
    regle(i, "v1", False)
    assert i.attend_evenements(5) == ["ev 0 marche vrai faux", "ev 1 consigne 2.5 1.5", "ev 2 nom «Ada» «»", "ev 2 mode 3 0", "ev 0 marche faux vrai"]
    # L'indicateur que le diagramme écrit dans chaque cadre arrive à la page, comme toute valeur.
    i.attend(lambda p: p.valeurs.get("v5") == 5)
    arrete(i)
    assert i.sorties[0] == "banc : départ" and i.sorties[-2:] == ["banc : fin", "perdus 0"]


def test_une_valeur_reglee_par_la_page_est_un_evenement(lance):
    """Chaque valeur que la page règle arrive au diagramme comme un événement « valeur changée », dans le cadre de sa
    commande, avec son nom, sa valeur et celle d'avant, relues dans le type de la commande : un booléen, un nombre, un
    texte, et une variable globale du projet."""
    verifie_valeurs(lance)


def test_un_indicateur_ne_se_regle_pas_et_ne_fait_pas_d_evenement(lance):
    """La page ne règle pas un indicateur : la demande est refusée comme avant, et rien n'arrive au diagramme."""
    i = lance(env=VITE)
    code, reponse = i.regle("v5", 9)
    assert code == 200 and reponse["ok"] is False and "indicateur" in reponse["error"]
    regle(i, "v2", 0.5)
    assert i.attend_evenements(1) == ["ev 1 consigne 0.5 1.5"]
    arrete(i)


def test_une_valeur_refusee_ne_fait_pas_d_evenement(lance):
    """Une valeur qui ne convient pas à la commande (un texte pour un nombre) est refusée, la commande garde la sienne, et
    aucun événement ne part."""
    i = lance(env=VITE)
    code, reponse = i.regle("v2", "beaucoup")
    assert code == 200 and reponse["ok"] is False
    regle(i, "v2", 4)
    assert i.attend_evenements(1) == ["ev 1 consigne 4 1.5"]
    arrete(i)


def verifie_ordre(lance, combien=300):
    i = lance(env=VITE)
    for k in range(combien):
        regle(i, "v2", k)
        if k % 7 == 0:
            regle(i, "v3", f"n{k}")
    attendus, avant, nom = [], "1.5", ""
    for k in range(combien):
        attendus.append(f"ev 1 consigne {k} {avant}")
        avant = str(k)
        if k % 7 == 0:
            attendus.append(f"ev 2 nom «n{k}» «{nom}»")
            nom = f"n{k}"
    assert i.attend_evenements(len(attendus), delai=60) == attendus
    arrete(i)
    assert i.sorties[-1] == "perdus 0"


def test_l_ordre_est_garde_et_rien_n_est_perdu(lance):
    """Trois cents réglages à la suite, de deux commandes : le diagramme les reçoit tous, dans l'ordre où la page les a
    faits, et chacun porte en valeur d'avant la valeur du précédent."""
    verifie_ordre(lance)


def test_le_delai_d_un_geste_jusqu_au_diagramme(lance, tmp_path):
    """Mesure : le temps entre le départ d'un réglage et l'instant où le diagramme dit l'avoir pris — la requête, la
    file, le cadre, la sortie du banc. Sur cette machine, quelques millisecondes ; la fourchette de l'essai est large
    (une demi-seconde en médiane), il n'est là que pour voir un ordre de grandeur changer."""
    i = lance(env=VITE)
    durees = []
    for k in range(60):
        debut = time.perf_counter()
        regle(i, "v2", k + 10)
        i.attend_evenements(k + 1)
        durees.append((time.perf_counter() - debut) * 1000)
    arrete(i)
    mediane = statistics.median(durees)
    print(f"\ndélai d'un geste jusqu'au diagramme : médiane {mediane:.1f} ms, maximum {max(durees):.1f} ms, sur {len(durees)} réglages")
    assert mediane < 500, durees


def verifie_ecriture_du_diagramme(lance):
    i = lance("--ecrit", env=VITE)
    i.attend(lambda p: p.valeurs.get("v2") == 7.25)
    regle(i, "v2", 1)
    assert i.attend_evenements(1) == ["ev 1 consigne 1 7.25"]
    arrete(i)
    assert len(i.evenements()) == 2          # celui de « consigne », puis celui de « stop » : rien pour l'écriture du diagramme


def test_ce_que_le_diagramme_ecrit_n_est_pas_un_evenement(lance):
    """Le diagramme écrit lui-même une commande : la page le voit, mais aucun événement ne part — seuls les gestes de
    l'utilisateur en font. L'événement suivant porte bien cette valeur comme valeur d'avant."""
    verifie_ecriture_du_diagramme(lance)


class Labo:
    """Le banc lancé comme un VI exécuté depuis sa face-avant : l'éditeur lui donne un dossier, des valeurs de départ et un
    jeton, et le règle par son serveur local."""

    def __init__(self, exe, d, *args, values=None):
        self.dir = str(d)
        os.makedirs(self.dir, exist_ok=True)
        with open(os.path.join(self.dir, "init.json"), "w", encoding="utf-8") as f:
            json.dump({"token": JETON, "values": values or {}, "latched": []}, f)
        self.p = subprocess.Popen([exe, "--filaire-face=" + self.dir, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL)
        self.port = 0
        limite = time.time() + 20
        while time.time() < limite and self.p.poll() is None and not self.port:
            try:
                with open(os.path.join(self.dir, "port"), encoding="utf-8") as f:
                    self.port = int(f.read().strip() or 0)
            except (OSError, ValueError):
                time.sleep(0.005)
        assert self.port, "le banc n'a pas ouvert son serveur"

    def regle(self, ident, valeur):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.request("POST", f"/set?t={JETON}", body=json.dumps({"id": ident, "value": valeur}))
        r = c.getresponse()
        reponse = json.loads(r.read().decode("utf-8"))
        c.close()
        assert r.status == 200 and reponse["ok"] is True, (r.status, reponse)

    def fin(self, delai=20):
        sortie, erreur = self.p.communicate(timeout=delai)
        return self.p.returncode, sortie.splitlines(), erreur

    def tue(self):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait(10)


def verifie_labo(banc, tmp_path):
    e = Labo(banc, tmp_path / "face", values={"v2": 3.5, "v1": True})
    try:
        e.regle("v2", 4)
        e.regle("v4", True)
        code, lignes, erreur = e.fin()
    finally:
        e.tue()
    assert code == 0, (lignes, erreur)
    assert [sans_instant(x) for x in lignes] == ["banc : départ", "ev 1 consigne 4 3.5", "ev 0 stop vrai faux", "banc : fin", "perdus 0"]


def test_depuis_la_face_avant_de_l_editeur(banc, tmp_path):
    """Un VI exécuté depuis sa face-avant reçoit les mêmes événements quand l'éditeur règle ses commandes. Les valeurs de
    départ qu'il lui donne (init.json) n'en sont pas : le premier événement de « consigne » porte la valeur de départ comme
    valeur d'avant, et « marche », donnée vraie au départ, n'en fait aucun."""
    verifie_labo(banc, tmp_path)


def test_l_instant_est_celui_du_geste(lance):
    """L'instant d'un événement est celui du geste, pas celui où le diagramme le prend : deux réglages faits coup sur coup,
    pendant que le cadre du premier dure une demi-seconde, portent des instants proches (moins de 300 ms d'écart, pour un
    cadre de 500 ms), et lisibles sur le compteur du programme (ils croissent)."""
    i = lance("--lent=500", env=VITE)
    regle(i, "v2", 1)
    regle(i, "v2", 2)
    i.attend_evenements(2)
    premier, second = (instant(x) for x in i.evenements()[:2])
    assert 0 <= premier <= second < premier + 300, (premier, second)
    arrete(i)


# ----------------------------------------------------------------------------------------------------------------------
# Le bouton armé
# ----------------------------------------------------------------------------------------------------------------------

def verifie_bouton_arme(lance):
    i = lance("--lent=600", env=VITE)
    assert i.arme("v1")[1]["ok"] is True
    assert i.attend_evenements(1) == ["ev 0 marche vrai faux"]
    # Pendant que son cadre dure, le bouton reste enfoncé ; quand ce cadre a fini, il retombe sans que le diagramme l'ait lu.
    i.etat(since=0)
    assert i.valeurs["v1"] is True
    i.attend(lambda p: p.valeurs["v1"] is False, delai=10)
    # Il se presse de nouveau, et refait un événement.
    assert i.arme("v1")[1]["ok"] is True
    assert i.attend_evenements(2)[1] == "ev 0 marche vrai faux"
    i.attend(lambda p: p.valeurs["v1"] is False, delai=10)
    arrete(i)


def test_un_bouton_arme_retombe_quand_son_cadre_a_fini(lance):
    """Un bouton armé pressé fait un événement, de valeur vraie. Il reste enfoncé tant que le cadre qui le traite dure,
    et retombe quand ce cadre a fini, que le diagramme l'ait lu ou non : il n'a pas à poser la variable dans le cadre pour
    cela."""
    verifie_bouton_arme(lance)


def test_un_bouton_arme_lu_dans_son_cadre_s_y_lit_vrai(lance):
    """Le diagramme peut aussi lire le bouton dans son cadre, comme on y pose un terminal dans LabVIEW : il s'y lit vrai,
    une fois, et retombe aussitôt."""
    i = lance("--lire", env=VITE)
    assert i.arme("v1")[1]["ok"] is True
    assert i.attend_evenements(1) == ["ev 0 marche vrai faux lu:vrai"]
    i.attend(lambda p: p.valeurs["v1"] is False, delai=10)
    arrete(i)


def test_un_bouton_tenu_retombe_quand_il_est_relache(lance):
    """Un bouton armé « jusqu'au relâchement » : son événement est pris, son cadre finit, mais il ne retombe que relâché."""
    i = lance(env=VITE)
    assert i.arme("v1", tenu=True)[1]["ok"] is True
    assert i.attend_evenements(1) == ["ev 0 marche vrai faux"]
    regle(i, "v2", 9)                       # un autre cadre passe : le bouton est toujours tenu
    i.attend_evenements(2)
    i.etat(since=0)
    assert i.valeurs["v1"] is True
    assert i.demande("POST", f"/set?t={i.jeton}", {"id": "v1", "release": True})[1]["ok"] is True
    i.attend(lambda p: p.valeurs["v1"] is False, delai=10)
    assert len(i.evenements()) == 2          # le relâchement n'est pas un événement
    arrete(i)


# ----------------------------------------------------------------------------------------------------------------------
# La file
# ----------------------------------------------------------------------------------------------------------------------

def verifie_dernier(lance):
    i = lance("--dernier", "--lent=800", env=VITE)
    regle(i, "v2", 1)
    i.attend_evenements(1)
    for k in range(2, 11):                   # pendant que le cadre du premier dure
        regle(i, "v2", k)
    assert i.attend_evenements(2) == ["ev 1 consigne 1 1.5", "ev 1 consigne 10 1"]
    arrete(i)
    assert len(i.evenements()) == 3          # les deux de « consigne », et celui de « stop »


def test_ne_garder_que_le_dernier(lance):
    """Un cadre qui ne garde que le dernier : neuf réglages faits pendant que le diagramme est occupé ne laissent qu'un
    événement, qui porte la dernière valeur, et en valeur d'avant celle qu'avait la commande avant le premier des neuf."""
    verifie_dernier(lance)


def test_sans_cette_option_chaque_reglage_compte(lance):
    """Sans « ne garder que le dernier », les mêmes neuf réglages font neuf événements."""
    i = lance("--lent=300", env=VITE)
    for k in range(1, 11):
        regle(i, "v2", k)
    pris = i.attend_evenements(10, delai=30)
    assert pris[0] == "ev 1 consigne 1 1.5" and pris[9] == "ev 1 consigne 10 9"
    arrete(i)


def verifie_file_pleine(lance):
    i = lance("--file=5", "--lent=900", env=VITE)
    regle(i, "v2", 0)
    i.attend_evenements(1)
    for k in range(1, 21):                   # pendant que le cadre du premier dure : la file n'en garde que cinq
        regle(i, "v2", k)
    assert i.attend_evenements(6, delai=30) == ["ev 1 consigne 0 1.5"] + [f"ev 1 consigne {k} {k - 1}" for k in range(16, 21)]
    arrete(i)
    assert i.sorties[-1] == "perdus 15"


def test_une_file_pleine_efface_les_plus_anciens(lance):
    """La file d'une structure est bornée : pleine, elle efface son plus ancien événement pour garder le nouveau, et les
    compte. Vingt réglages pendant que le diagramme est occupé, pour une file de cinq : les cinq derniers restent."""
    verifie_file_pleine(lance)


def verifie_deux_structures(lance):
    i = lance("--deux", env=VITE)
    regle(i, "v1", True)
    assert i.attend_evenements(1) == ["ev 0 marche vrai faux"]
    assert i.attend_evenements(1, prefixe="ev2 ") == ["ev2 marche vrai"]
    regle(i, "v2", 3)                        # la seconde structure n'attend pas « consigne »
    i.attend_evenements(2)
    arrete(i)
    assert len(i.evenements("ev2 ")) == 1


def test_deux_structures_recoivent_chacune_leur_exemplaire(lance):
    """Deux structures qui attendent le même événement en reçoivent chacune un exemplaire ; ce qu'une seule attend ne va
    qu'à elle."""
    verifie_deux_structures(lance)


# ----------------------------------------------------------------------------------------------------------------------
# La fenêtre qui se ferme, le délai, le programme sans fenêtre
# ----------------------------------------------------------------------------------------------------------------------

def verifie_fermeture(lance):
    i = lance("--lent=200", env=VITE)        # chaque cadre dure : le diagramme a besoin du temps qu'on lui laisse
    regle(i, "v2", 2)
    i.attend_evenements(1)
    assert i.au_revoir() == OK
    # Aucune commande d'arrêt : c'est le cadre « fenêtre fermée » qui laisse au diagramme le temps de finir de lui-même.
    assert i.sortie() == 0
    assert [sans_instant(x) for x in i.sorties] == ["banc : départ", "ev 1 consigne 2 1.5", "ev 3 - fermée", "banc : fin", "perdus 0"]


def test_fermer_la_fenetre_est_un_evenement(lance):
    """L'utilisateur ferme la fenêtre : la structure reçoit « fenêtre fermée », après ce qui attendait déjà dans sa file, et
    le diagramme finit de lui-même — sans commande d'arrêt, que la fenêtre aurait mise à vrai."""
    verifie_fermeture(lance)


def test_sans_cadre_fenetre_fermee_ni_commande_d_arret_le_programme_s_arrete_la(lance):
    """Sans cadre « fenêtre fermée » ni commande d'arrêt, rien ne dit au diagramme que la fenêtre se ferme : le programme
    s'arrête sur-le-champ, comme avant."""
    i = lance("--sourd", env=VITE)
    assert i.au_revoir() == OK
    assert i.sortie() == 0
    assert i.sorties == ["banc : départ"]


def verifie_commande_d_arret(lance):
    i = lance("--sourd", "--arret", env=VITE)
    assert i.au_revoir() == OK
    assert i.sortie() == 0
    assert [sans_instant(x) for x in i.sorties] == ["banc : départ", "ev 0 stop vrai faux", "banc : fin", "perdus 0"]


def test_la_commande_d_arret_que_la_fermeture_presse_fait_son_evenement(lance):
    """La commande d'arrêt de l'IHM, que la fermeture de la fenêtre met à vrai, est pressée pour l'utilisateur : son
    événement « valeur changée » part, et une boucle qui n'attend que lui finit."""
    verifie_commande_d_arret(lance)


def test_la_commande_d_arret_passe_avant_fenetre_fermee(lance):
    """Avec une commande d'arrêt et un cadre « fenêtre fermée », le diagramme reçoit d'abord l'événement de la commande."""
    i = lance("--arret", "--lent=100", env=VITE)
    assert i.au_revoir() == OK
    assert i.sortie() == 0
    assert [sans_instant(x) for x in i.evenements()][:1] == ["ev 0 stop vrai faux"]


def verifie_delai(lance):
    i = lance("--delai=60", env=VITE)
    i.attend_evenements(4)
    regle(i, "v2", 5)
    arrete(i)
    lignes = i.evenements()
    delais = [instant(x) for x in lignes if x.startswith("ev 4 - délai")]
    assert len(delais) >= 4 and "ev 1 consigne 5 1.5" in [sans_instant(x) for x in lignes]
    # Chaque « délai écoulé » vient au moins 60 ms après le précédent (une fourchette large vers le haut : la machine peut être chargée).
    ecarts = [b - a for a, b in zip(delais, delais[1:4])]
    assert all(55 <= e < 3000 for e in ecarts), ecarts


def test_le_delai_ecoule(lance):
    """Une structure qui a un délai exécute son cadre « délai écoulé » chaque fois que rien n'est venu à temps ; un événement
    qui arrive est pris sans attendre la fin du délai."""
    verifie_delai(lance)


def test_un_programme_sans_fenetre(banc):
    """Sans fenêtre, aucun événement ne viendra. La structure reçoit « fenêtre fermée » à sa première attente, si un cadre
    la traite : une boucle qui tourne jusque-là finit d'elle-même. Sans ce cadre, une attente bornée dure son délai ;
    une attente sans délai lève l'erreur −20, au lieu d'attendre pour toujours."""
    r = subprocess.run([banc, "--sans-fenetre"], capture_output=True, text=True, timeout=30)
    assert (r.returncode, [sans_instant(x) for x in r.stdout.splitlines()]) == (0, ["banc : départ", "ev 3 - fermée", "banc : fin", "perdus 0"])
    r = subprocess.run([banc, "--sans-fenetre", "--sourd", "--delai=30", "--tours=0"], capture_output=True, text=True, timeout=30)
    assert (r.returncode, [sans_instant(x) for x in r.stdout.splitlines()]) == (0, ["banc : départ", "ev 4 - délai", "banc : fin", "perdus 0"])
    r = subprocess.run([banc, "--sans-fenetre", "--sourd"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 1
    assert "Erreur -20 : cette structure d'événements attend sans délai, et le programme n'a pas de fenêtre" in r.stderr
    assert "(banc, structure d'événements)" in r.stderr


def verifie_tache(lance):
    i = lance("--tache=800", env=VITE)
    regle(i, "v2", 8)                        # la tâche a pris son événement et fini : elle n'en attend qu'un
    i.attend(lambda p: p.fini)
    i.au_revoir()
    assert i.sortie() == 0
    assert [sans_instant(x) for x in i.sorties] == ["banc : départ", "ev 1 consigne 8 1.5", "banc : la tâche a fini", "banc : fin", "perdus 0"]
    # Sans événement : l'arrêt demandé coupe l'attente sans délai, et c'est le cadre « délai écoulé » qui s'exécute.
    i = lance("--tache=300", env=VITE)
    i.attend(lambda p: p.fini, delai=6)
    i.au_revoir()
    assert i.sortie() == 0
    assert [sans_instant(x) for x in i.sorties] == ["banc : départ", "ev 4 - délai", "banc : la tâche a fini", "banc : fin", "perdus 0"]


def test_dans_une_tache_l_arret_demande_coupe_l_attente(lance):
    """Une structure d'événements dans une tâche qui a un jeton d'arrêt : son attente sans délai tourne court quand l'arrêt
    est demandé, comme celles des files d'attente, et le cadre « délai écoulé » s'exécute."""
    verifie_tache(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Ce qu'on fait d'un élément sans rien y régler (format 51 des VI)
# ----------------------------------------------------------------------------------------------------------------------

ATTENDUS = {"v1": ["click", "key"], "#d1": ["click", "double"], "v3": ["key"], "": ["key"], "#d2": ["focus", "blur"]}


def geste(i, cible, sorte, **quoi):
    """La page annonce un geste : ce que le programme en répond."""
    code, reponse = i.demande("POST", f"/set?t={i.jeton}", {"id": cible, "event": sorte, **quoi})
    assert code == 200, (code, reponse)
    return reponse


def verifie_gestes(lance):
    i = lance("--gestes", env=VITE)
    regle(i, "v1", True)
    for cible, sorte, quoi in (("v1", "click", {"shown": "v1", "x": 12, "y": 7}), ("#d1", "click", {"x": 3, "y": -4}), ("#d1", "double", {"x": 3, "y": 4, "shown": "v2"}),
                               ("v3", "key", {"shown": "v3", "key": "Ctrl+É"}), ("", "key", {"key": "Entrée"}), ("#d2", "focus", {}), ("#d2", "blur", {"shown": "inconnue"}), ("v1", "key", {"key": "Espace"})):
        assert geste(i, cible, sorte, **quoi) == {"ok": True}, (cible, sorte)
    assert i.attend_evenements(8, prefixe="geste ") == [
        "geste 5 marche clic 12,7 «» true", "geste 5 Texte1 clic 3,-4 «» -", "geste 5 Texte1 double clic 3,4 «» 1.5",
        'geste 6 nom touche 0,0 «Ctrl+É» ""', "geste 6 - touche 0,0 «Entrée» -", "geste 7 Panneau1 focus reçu 0,0 «» -", "geste 7 Panneau1 focus perdu 0,0 «» -",
        "geste 6 marche touche 0,0 «Espace» true"]
    # Ce qu'un bouton règle passe avant le clic qui l'a réglé.
    assert [sans_instant(x) for x in i.sorties[1:3]] == ["ev 0 marche vrai faux", "geste 5 marche clic 12,7 «» true"]
    arrete(i)


def test_un_clic_une_touche_le_clavier_qui_vient(lance):
    """Ce qu'on fait d'un élément sans rien y régler est un événement pour le cadre qui l'attend : un clic, un double clic,
    avec l'endroit ; une touche, avec son nom ; le clavier qui vient, et qui s'en va. L'événement porte l'ID de l'élément —
    rien, dans la fenêtre —, ce que vaut la variable qu'il montre, s'il en montre une que le programme connaît, et son
    instant."""
    verifie_gestes(lance)


def verifie_attendus(lance):
    i = lance("--gestes", env=VITE)
    assert i.etat(since=0)["hears"] == ATTENDUS
    regle(i, "v2", 3)
    assert "hears" not in i.etat(since=1)
    arrete(i)
    i = lance(env=VITE)
    assert "hears" not in i.etat(since=0)
    arrete(i)


def test_la_page_apprend_ce_que_le_programme_attend(lance):
    """Le premier état dit à la page les gestes que le programme attend, par cible : elle n'annonce que ceux-là. Les états
    suivants ne le redisent pas, et un programme qui n'en attend aucun n'en dit rien."""
    verifie_attendus(lance)


def verifie_clic_a_deux(lance):
    i = lance("--gestes", "--deux", env=VITE)
    assert i.etat(since=0)["hears"] == ATTENDUS
    assert geste(i, "v1", "click", shown="v1", x=1, y=2) == {"ok": True}
    assert i.attend_evenements(1, prefixe="geste ") == ["geste 5 marche clic 1,2 «» false"]
    assert i.attend_evenements(1, prefixe="geste2 ") == ["geste2 marche clic false"]
    arrete(i)


def test_deux_structures_attendent_le_meme_clic(lance):
    """Deux structures qui attendent le même clic en reçoivent chacune un exemplaire ; la page, elle, n'apprend cette
    attente qu'une fois, et n'annonce ce clic qu'une fois."""
    verifie_clic_a_deux(lance)


def verifie_refuses(lance):
    i = lance("--gestes", env=VITE)
    for cible, sorte, quoi, dit in (("v2", "click", {}, "rien n'attend ce geste"), ("#d1", "key", {"key": "A"}, "rien n'attend ce geste"), ("", "click", {}, "rien n'attend ce geste"),
                                    ("v1", "clic", {}, "la demande annonce un geste inconnu"), ("v1", "value", {}, "la demande annonce un geste inconnu"),
                                    ("v1", "", {}, "la demande annonce un geste inconnu"), ("v1", 3, {}, "la demande annonce un geste inconnu"),
                                    ("v3", "key", {"key": 13}, "la demande ne dit pas quelle touche"), ("v3", "key", {"key": "x" * 65}, "la demande ne dit pas quelle touche"),
                                    ("v1", "click", {"shown": 1}, "la demande ne dit pas quelle variable montre l'élément")):
        assert geste(i, cible, sorte, **quoi) == {"ok": False, "error": dit}, (cible, sorte, quoi)
    # Un endroit qui n'en est pas un se lit zéro : le geste, lui, a eu lieu. Une variable est la sienne, sans qu'on le redise.
    assert geste(i, "v1", "click", x="loin", y=1e9) == {"ok": True}
    assert i.attend_evenements(1, prefixe="geste ") == ["geste 5 marche clic 0,0 «» false"]
    arrete(i)


def test_un_geste_que_rien_n_attend_est_refuse(lance):
    """Un geste que nul cadre n'attend, sur cette cible, est refusé, comme un mot que le programme ne connaît pas, une
    touche ou une variable qui ne se lisent pas : rien n'arrive au diagramme."""
    verifie_refuses(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Ce qu'on fait dans un tableur, dans un arbre (format 53 des VI)
# ----------------------------------------------------------------------------------------------------------------------

def verifie_cases(lance):
    i = lance("--cases", env=VITE)
    assert i.etat(since=0)["hears"] == {"v2": ["cell", "pick"], "v3": ["open", "fold"]}
    for cible, sorte, cases in (("v2", "cell", [[0, 2, "é « x »"], [0, 3, ""], [7, 0, "nom"]]), ("v2", "pick", [[-1, 4, "4"]]), ("v3", "open", [[-1, -1, "a/b"], [-1, -1, "c"]]), ("v3", "fold", [[-1, -1, "a/b"]]),
                                ("v2", "pick", [[2.0, -5, "x"]])):
        assert geste(i, cible, sorte, at=cases) == {"ok": True}, (cible, sorte)
    assert i.attend_evenements(8, prefixe="case ") == [
        "case 8 consigne case changée 0,2 «é « x »» 1.5", "case 8 consigne case changée 0,3 «» 1.5", "case 8 consigne case changée 7,0 «nom» 1.5", "case 8 consigne case choisie -1,4 «4» 1.5",
        'case 9 nom branche ouverte -1,-1 «a/b» ""', 'case 9 nom branche ouverte -1,-1 «c» ""', 'case 9 nom branche refermée -1,-1 «a/b» ""', "case 8 consigne case choisie 2,-1 «x» 1.5"]
    # Les cases d'un même geste ont le même instant : celui du geste.
    assert len({x.rsplit(" ", 1)[1] for x in i.sorties if x.startswith("case 8 consigne case changée")}) == 1, i.sorties
    arrete(i)


def test_une_case_une_branche(lance):
    """Une case changée ou choisie, une branche ouverte ou refermée : un événement chacune, dans l'ordre où la page les dit
    d'un seul geste, avec sa ligne, sa colonne, le nom de celle-ci ou de la branche, et le même instant. Un rang négatif,
    quel qu'il soit, se lit −1 : toute la ligne, ou toute la colonne."""
    verifie_cases(lance)


def verifie_beaucoup_de_cases(lance):
    i = lance("--cases", env=VITE)
    assert geste(i, "v2", "cell", at=[[k, 0, "a"] for k in range(1000)]) == {"ok": True}
    assert i.attend_evenements(1000, prefixe="case ")[-1] == "case 8 consigne case changée 999,0 «a» 1.5"
    # Pris l'un après l'autre, ils ont tous l'instant du geste, à la milliseconde près.
    assert len({instant(x) for x in i.evenements("case ")[:1000]}) == 1
    assert geste(i, "v2", "cell", at=[[k, 0, "a"] for k in range(1001)]) == {"ok": True}
    assert geste(i, "v2", "pick", at=[[0, 0, "a"]]) == {"ok": True}
    assert i.attend_evenements(1002, prefixe="case ")[1000:] == ["case 8 consigne case changée -1,-1 «» 1.5", "case 8 consigne case choisie 0,0 «a» 1.5"]
    arrete(i)
    assert i.sorties[-1] == "perdus 0"


def test_au_dela_de_mille_cases_un_seul_evenement(lance):
    """Mille cases changées d'un geste font mille événements, du même instant. Au-delà, un seul, sans ligne, sans colonne et
    sans nom : il n'y a plus qu'à relire la valeur. Rien de ce qui attendait dans la file ne s'y perd."""
    verifie_beaucoup_de_cases(lance)


def verifie_cases_refusees(lance):
    i = lance("--cases", "--gestes", env=VITE)
    perdu = {"ok": False, "error": "la demande ne dit ni quelle case, ni quelle branche"}
    for quoi in ({}, {"at": []}, {"at": {}}, {"at": 3}, {"at": [3]}, {"at": [[]]}, {"at": [[1, 2]]}, {"at": [[1, 2, 3]]}, {"at": [[1, 2, "a", 4]]}, {"at": [[1, 2, "a"], [1]]}):
        assert geste(i, "v2", "cell", **quoi) == perdu, quoi
    assert geste(i, "v3", "cell", at=[[0, 0, "a"]]) == {"ok": False, "error": "rien n'attend ce geste"}
    assert geste(i, "v2", "cell", at=[[0, 0, "a"]], shown=3) == {"ok": False, "error": "la demande ne dit pas quelle variable montre l'élément"}
    assert geste(i, "v1", "click", at=3, x=1, y=1) == {"ok": True}                        # un clic n'a pas de case : ce qui en dit une ne compte pas
    assert i.attend_evenements(1, prefixe="geste ") == ["geste 5 marche clic 1,1 «» false"]
    arrete(i)
    assert not [x for x in i.sorties if x.startswith("case ")], i.sorties


def test_une_case_mal_dite_est_refusee(lance):
    """Une annonce qui ne dit ni ligne, ni colonne, ni nom, ou les dit mal, est refusée en entier : aucune de ses cases
    n'arrive au diagramme."""
    verifie_cases_refusees(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Les fautes posées, les sanitizers
# ----------------------------------------------------------------------------------------------------------------------

EVENEMENTS = os.path.join(RESOURCES, "panel_events.h")
RUNTIME = os.path.join(RESOURCES, "fl_events.h")
PANNEAU = os.path.join(RESOURCES, "fl_panel.h")

FAUTES = [
    ("la page règle sans événement", TRANSPORT, "if (!userAssign(*slot, *value, flag(\"latch\"), flag(\"held\"), error)) return failure(error);",
     "if (!slot->assign(*value, flag(\"latch\"), flag(\"held\"), error)) return failure(error);", verifie_valeurs),
    ("la fermeture n'est pas dite aux structures", TRANSPORT, "    if (windowClosing()) pressed = true;\n", "", verifie_fermeture),
    ("la fermeture dite ne laisse pas de temps au diagramme", TRANSPORT, "    if (windowClosing()) pressed = true;\n", "    windowClosing();\n", verifie_fermeture),
    ("la commande d'arrêt est pressée sans événement", TRANSPORT, "pressed = userAssign(*slot, \"true\", false, false, ignored);",
     "pressed = slot->assign(\"true\", false, false, ignored);", verifie_commande_d_arret),
    ("la fenêtre ne s'annonce pas", TRANSPORT, "    windowOpen();   // la fenêtre est là : ses gestes sont des événements (panel_events.h)\n", "", verifie_valeurs),
    ("les valeurs de départ sont des événements", TRANSPORT, "if (!slot.assign(found->second, !slot.everyone && r.latched.count(slot.id) > 0, false, error))",
     "if (!userAssign(slot, found->second, !slot.everyone && r.latched.count(slot.id) > 0, false, error))", "labo"),
    ("la face-avant de l'éditeur ne s'annonce pas", TRANSPORT,
     "    windowOpen();   // la face-avant de l'éditeur règle des commandes : ses gestes sont des événements (panel_events.h)\n", "", "labo"),
    ("la valeur d'avant n'est pas lue", EVENEMENTS, "        if (!slot.snapshot(0, before, ignored)) before.clear();\n", "        (void)ignored;\n", verifie_valeurs),
    ("l'événement part même si la valeur est refusée", EVENEMENTS, "    if (!slot.assign(json, latch, held, error)) return false;\n    if (heard) {",
     "    const bool taken = slot.assign(json, latch, held, error);\n    if (heard) {", "refus"),
    ("une file pleine grandit", EVENEMENTS, "        if (queue_.size() >= capacity_) {\n", "        if (false) {\n", verifie_file_pleine),
    ("une file pleine efface le plus récent", EVENEMENTS, "            queue_.pop_front();\n            ++lost_;\n", "            ++lost_;\n            return;\n", verifie_file_pleine),
    ("« ne garder que le dernier » n'est pas suivi", EVENEMENTS, "            if (w.last) {\n", "            if (false) {\n", verifie_dernier),
    ("le dernier gardé prend aussi sa valeur d'avant", EVENEMENTS, "                    e.value = value;\n                    e.at = at;\n",
     "                    e.value = value;\n                    e.before = before;\n                    e.at = at;\n", verifie_dernier),
    ("une structure prend ce qu'une autre attend", EVENEMENTS, "            if (w.kind != kEventValue || w.id != slot.id) continue;\n            if (w.last) {",
     "            if (w.kind != kEventValue) continue;\n            if (w.last) {", verifie_deux_structures),
    ("« fenêtre fermée » passe devant ce qui attend", EVENEMENTS, "        e.frame = closing->frame;\n        e.at = at;\n        push(std::move(e));\n",
     "        e.frame = closing->frame;\n        e.at = at;\n        queue_.clear();\n        push(std::move(e));\n", "fermeture occupée"),
    ("le bouton armé ne retombe pas", RUNTIME, "        if (event_.slot) event_.slot->taken();\n", "        (void)event_;\n", verifie_bouton_arme),
    ("la commande n'apprend pas que son événement est traité", PANNEAU, "        if constexpr (std::is_same_v<T, bool>) (void)static_cast<bool>(*this);\n", "", verifie_bouton_arme),
    ("l'instant est celui où l'événement est pris", RUNTIME, "(event_.at - events_detail::tick_origin)", "(std::chrono::steady_clock::now() - events_detail::tick_origin)", "instant"),
    ("l'arrêt demandé ne coupe pas l'attente", RUNTIME, "            if (watched && (slice < 0 || slice > 20)) slice = 20;\n", "", verifie_tache),
    ("le délai n'est pas attendu", RUNTIME, "steady::now() + std::chrono::milliseconds(timeout_ms > 0 ? timeout_ms : 0);", "steady::now();", verifie_delai),
    ("un geste arrive au cadre d'un autre élément", EVENEMENTS, "            if (w.kind != gesture.kind || w.id != id) continue;\n", "            if (w.kind != gesture.kind) continue;\n", verifie_gestes),
    ("un geste arrive au cadre d'une autre sorte", EVENEMENTS, "            if (w.kind != gesture.kind || w.id != id) continue;\n", "            if (!isGesture(w.kind) || w.id != id) continue;\n", verifie_gestes),
    ("la valeur de la variable montrée n'est pas lue", EVENEMENTS, "    if (shown && shown->snapshot(0, json, ignored)) value = std::make_shared<const std::string>(std::move(json));\n",
     "    (void)ignored;\n", verifie_gestes),
    ("un geste oublie l'ID de son élément", EVENEMENTS, "            e.source = w.source;\n", "", verifie_gestes),
    ("un geste que rien n'attend est accepté", EVENEMENTS, "    if (!heard) return false;\n", "", verifie_refuses),
    ("une cible attendue de deux cadres est dite deux fois", EVENEMENTS, "            if (!known) out.push_back({w.id, w.kind});\n", "            out.push_back({w.id, w.kind});\n            (void)known;\n", verifie_clic_a_deux),
    ("la page n'apprend pas ce que le programme attend", TRANSPORT, "    if (since == 0) more += hears();\n", "", verifie_attendus),
    ("la page l'apprend à chaque état", TRANSPORT, "    if (since == 0) more += hears();\n", "    more += hears();\n", verifie_attendus),
    ("la variable montrée n'est pas cherchée", TRANSPORT, "        if (s->id == shown) slot = s;\n", "        if (s->id == id) slot = s;\n", verifie_gestes),
    ("d'un collage, une seule case arrive", EVENEMENTS, "    for (const Gesture& gesture : gestures)\n        for (EventPort* p : h.ports) p->offerGesture(id, gesture, value, now);\n",
     "    for (EventPort* p : h.ports) p->offerGesture(id, gestures.front(), value, now);\n", verifie_cases),
    ("une case arrive sans sa ligne", EVENEMENTS, "            e.row = gesture.row;\n", "", verifie_cases),
    ("une case arrive sans sa colonne", EVENEMENTS, "            e.col = gesture.col;\n", "", verifie_cases),
    ("une branche arrive sans son nom", EVENEMENTS, "            e.name = gesture.name;\n", "", verifie_cases),
    ("un rang négatif reste tel quel", TRANSPORT, "        return read >= 0 && read < 2e9 ? static_cast<int>(read) : -1;\n", "        return static_cast<int>(read);\n", verifie_cases),
    ("plus de mille cases font autant d'événements", EVENEMENTS, "    if (gestures.size() > kEventMany) {\n", "    if (false) {\n", verifie_beaucoup_de_cases),
    ("mille cases n'en font déjà plus qu'un", EVENEMENTS, "    if (gestures.size() > kEventMany) {\n", "    if (gestures.size() >= kEventMany) {\n", verifie_beaucoup_de_cases),
    ("une annonce sans case est acceptée", TRANSPORT, "    return !gestures.empty();\n", "    return true;\n", verifie_cases_refusees),
    ("une case à demi dite est acceptée", TRANSPORT, "        if (!splitArray(place, parts) || parts.size() != 3 || !stringOf(parts[2], one.name)) return false;\n",
     "        if (!splitArray(place, parts) || parts.size() < 2) return false;\n        if (parts.size() > 2) (void)stringOf(parts[2], one.name);\n", verifie_cases_refusees),
    ("un endroit trop loin déborde", TRANSPORT, "        return read > -1e6 && read < 1e6 ? static_cast<int>(read) : 0;\n", "        return static_cast<int>(read);\n", verifie_refuses),
]


def verifie_refus(lance):
    i = lance(env=VITE)
    assert i.regle("v2", "beaucoup")[1]["ok"] is False
    regle(i, "v2", 4)
    assert i.attend_evenements(1) == ["ev 1 consigne 4 1.5"]
    arrete(i)
    assert len(i.evenements()) == 2


def verifie_fermeture_occupee(lance):
    i = lance("--lent=600", env=VITE)
    regle(i, "v2", 1)
    i.attend_evenements(1)
    regle(i, "v2", 2)                        # attend dans la file pendant que le cadre du premier dure
    assert i.au_revoir() == OK
    assert i.sortie() == 0
    assert [sans_instant(x) for x in i.evenements()] == ["ev 1 consigne 1 1.5", "ev 1 consigne 2 1", "ev 3 - fermée"]


def verifie_instant(lance):
    i = lance("--lent=500", env=VITE)
    regle(i, "v2", 1)
    regle(i, "v2", 2)
    i.attend_evenements(2)
    premier, second = (instant(x) for x in i.evenements()[:2])
    assert 0 <= premier <= second < premier + 300, (premier, second)
    arrete(i)


def test_fermer_la_fenetre_passe_apres_ce_qui_attend(lance):
    """« Fenêtre fermée » prend sa place dans la file : un événement arrivé avant elle, que le diagramme occupé n'a pas
    encore pris, est traité d'abord."""
    verifie_fermeture_occupee(lance)


@pytest.mark.parametrize("nom,fichier,ancre,remplace,verification", FAUTES, ids=[f[0] for f in FAUTES])
def test_les_essais_voient_les_fautes(tmp_path, lance, nom, fichier, ancre, remplace, verification):
    """Chaque faute change un texte d'une source, qui s'y trouve exactement une fois ; la vérification nommée doit la voir."""
    with open(fichier, encoding="utf-8") as f:
        source = f.read()
    assert source.count(ancre) == 1, (nom, source.count(ancre))
    # Une copie du runtime, où le fichier fautif remplace le bon : un en-tête en inclut un autre du même dossier, et
    # c'est la copie entière qu'il faut pour que tous prennent le fautif.
    d = tmp_path / "src"
    d.mkdir()
    for fichier_du_runtime in os.listdir(RESOURCES):
        if fichier_du_runtime.endswith((".h", ".cpp")):
            shutil.copyfile(os.path.join(RESOURCES, fichier_du_runtime), d / fichier_du_runtime)
    (d / os.path.basename(fichier)).write_text(source.replace(ancre, remplace), encoding="utf-8")
    mutant = compile_(tmp_path, "mutant", "-O0", racine=str(d))

    def lanceur(*args, **k):
        return lance(*args, exe=mutant, **k)

    with pytest.raises((AssertionError, OSError, ValueError, KeyError, pytest.fail.Exception)):
        if verification == "labo":
            verifie_labo(mutant, tmp_path)
        elif verification == "refus":
            verifie_refus(lanceur)
        elif verification == "fermeture occupée":
            verifie_fermeture_occupee(lanceur)
        elif verification == "instant":
            verifie_instant(lanceur)
        else:
            verification(lanceur)


def test_sous_asan_et_ubsan(banc_asan, tmp_path):
    """Les mêmes scénarios, le banc compilé avec ASan et UBSan : aucune erreur de mémoire ni comportement indéfini, dans
    la file comme dans les fils du serveur qui la remplissent."""
    lances = []

    def lanceur(*args, **k):
        lances.append(Page(banc_asan, *args, **k))
        return lances[-1]

    try:
        verifie_valeurs(lanceur)
        verifie_ordre(lanceur, combien=80)
        verifie_bouton_arme(lanceur)
        verifie_dernier(lanceur)
        verifie_file_pleine(lanceur)
        verifie_deux_structures(lanceur)
        verifie_fermeture(lanceur)
        verifie_commande_d_arret(lanceur)
        verifie_fermeture_occupee(lanceur)
        verifie_tache(lanceur)
        verifie_gestes(lanceur)
        verifie_refuses(lanceur)
        verifie_clic_a_deux(lanceur)
        verifie_cases(lanceur)
        verifie_beaucoup_de_cases(lanceur)
        verifie_cases_refusees(lanceur)
        verifie_labo(banc_asan, tmp_path)
    finally:
        for i in lances:
            i.tue()
    for i in lances:
        assert not [x for x in i.erreurs if "Sanitizer" in x or "runtime error" in x], i.erreurs
