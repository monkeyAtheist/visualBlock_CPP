"""Un élément de l'IHM visé par l'ID reçu sur un fil, au plus près (format 54 des VI) : ce que resources/fl_elements.h fait des
nœuds « Propriétés » et « Méthode » qui visent ainsi, par le banc tests/banc_proprietes.cpp, un petit programme fait comme le
code généré, avec sa table d'éléments. Les essais jouent la page, et donnent ses ordres au banc par sa commande « ordre ».

L'ID trouve sa cible : un élément, une variable par son nom, le premier qui le porte ; un texte vide et un élément que cette
IHM ne montre pas ne visent rien, sans erreur ; un ID que rien ne porte est l'erreur −22. Un réglage écrit part avec l'état,
sous l'identifiant de l'élément, comme pour une cible choisie dans la fiche ; une lecture rend sa fiche, puis ce qui y a été
écrit. Un réglage, une méthode que l'élément n'a pas ne changent rien. Puis sans fenêtre, des fautes posées dans la source,
et le tout sous ASan et UBSan.

    python3 -m pytest tests/test_element_recu_transport.py
"""
import os
import shutil
import subprocess

import pytest

from test_ihm_transport import VITE
from test_methodes_transport import appels, donnes
from test_proprietes_transport import RESOURCES, Page, arrete, banc, banc_asan, compile_, lance  # noqa: F401

INCONNU = "aucun élément de l'IHM n'a pour ID « {} », et aucune variable de ce nom n'y est montrée"


# ----------------------------------------------------------------------------------------------------------------------
# Ce que l'ID désigne
# ----------------------------------------------------------------------------------------------------------------------

def verifie_cible(lance):
    i = lance(env=VITE)
    for ident in ("Cadran", "consigne", "Vide", "-", "Ailleurs", "cadran", "Cadran ", "v3"):
        i.ordonne("vise " + ident)
    dits = [x for x in i.sorties if x.startswith(("vise ", "erreur "))]
    # « Cadran » deux fois dans la table : le premier l'emporte. Une majuscule compte ; l'identifiant d'une variable n'est pas son nom.
    assert dits == ["vise Cadran #Cadran, de l'élément « Cadran »", "vise consigne v3, de « consigne »", "vise Vide #Vide, du décor « Vide »", "vise - rien", "vise Ailleurs rien",
                    "erreur -22 : " + INCONNU.format("cadran"), "vise Cadran #Cadran, de l'élément « Cadran »", "erreur -22 : " + INCONNU.format("v3")], dits
    arrete(i)


def test_un_id_trouve_sa_cible(lance):
    """Un élément par son ID, une variable par son nom ; le premier qui porte un nom le garde. Un texte vide, un élément du projet
    que l'IHM de ce programme ne montre pas : rien, sans erreur. Un ID que rien ne porte : l'erreur −22, qui le nomme."""
    verifie_cible(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Ses réglages
# ----------------------------------------------------------------------------------------------------------------------

def verifie_lectures(lance):
    i = lance(env=VITE)
    for ordre in ("vD Cadran max", "vI Cadran digits", "vS Cadran unit", "vB Cadran hideLabel", "vD consigne max", "vD Courbe min", "vI Courbe digits"):
        i.ordonne(ordre)
    assert i.lus() == ["Cadran.max 10", "Cadran.digits 2", "Cadran.unit « V »", "Cadran.hideLabel vrai", "consigne.max 5", "Courbe.min nan", "Courbe.digits -1"], i.lus()
    # Ce que l'élément n'a pas, ce qu'on ne vise pas : le réglage absent.
    for ordre in ("vD Courbe max", "vI consigne digits", "vS consigne unit", "vB Courbe hideLabel", "vD - max", "vI Ailleurs digits", "vS - unit", "vB Ailleurs hideLabel"):
        i.ordonne(ordre)
    assert i.lus()[7:] == ["Courbe.max nan", "consigne.digits -1", "consigne.unit «  »", "Courbe.hideLabel faux", "-.max nan", "Ailleurs.digits -1", "-.unit «  »",
                           "Ailleurs.hideLabel faux"], i.lus()
    i.etat(since=0)
    assert i.proprietes() == {}, i.valeurs                       # lire n'écrit rien
    arrete(i)


def test_une_lecture_rend_la_fiche(lance):
    """Tant que le diagramme n'a rien écrit, une lecture rend ce que dit la fiche de l'élément, de chaque type ; « pas un nombre »
    et −1 quand elle n'en dit rien. Un réglage que cet élément n'a pas, un élément qu'on ne vise pas : le réglage absent, d'office
    de son type. Aucune lecture ne part vers la page."""
    verifie_lectures(lance)


def verifie_ecritures(lance):
    i = lance(env=VITE)
    i.ordonne("vd Cadran max 50")
    assert i.recoit("#Cadran.max") == 50
    i.ordonne("vi Cadran digits 99")                             # borné par le code généré, comme pour une cible fixe
    assert i.recoit("#Cadran.digits") == 12
    i.ordonne("vs Cadran unit mV/s et plus")
    assert i.recoit("#Cadran.unit") == "mV/s et plus"
    i.ordonne("vb Cadran hideLabel 0")
    assert i.recoit("#Cadran.hideLabel") is False
    i.ordonne("vd consigne max 7.5")
    assert i.recoit("v3.max") == 7.5
    # Une lecture rend ce qui est écrit, par l'ID comme par la cible fixe : c'est le même réglage.
    for ordre in ("vD Cadran max", "D #Cadran.max", "vS Cadran unit", "vB Cadran hideLabel", "vD consigne max", "D v3.max"):
        i.ordonne(ordre)
    assert i.lus() == ["Cadran.max 50", "#Cadran.max 50", "Cadran.unit « mV/s et plus »", "Cadran.hideLabel faux", "consigne.max 7.5", "v3.max 7.5"], i.lus()
    # Ce que l'élément n'a pas, ce qu'on ne vise pas : rien ne part.
    recu = dict(i.proprietes())
    for ordre in ("vd Courbe max 3", "vs consigne unit A", "vd - max 3", "vd Ailleurs max 3", "vb Vide hideLabel 1"):
        i.ordonne(ordre)
    i.etat(since=0)
    assert i.proprietes() == recu, i.valeurs
    arrete(i)


def test_une_ecriture_part_sous_l_identifiant_de_l_element(lance):
    """Un réglage écrit à l'élément reçu arrive à la page comme celui d'une cible fixe : sous « #Cadran.max », ou « v3.max » pour une
    variable visée par son nom. Les deux se relisent l'un l'autre. Écrire un réglage que l'élément n'a pas, ou à rien, n'envoie
    rien."""
    verifie_ecritures(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Ses méthodes
# ----------------------------------------------------------------------------------------------------------------------

def verifie_methodes(lance):
    i = lance(env=VITE)
    i.etat()
    i.ordonne("vclavier Cadran")
    assert donnes(i) == [{"id": "#Cadran", "do": "focus"}]
    i.ordonne("vclavier consigne")
    assert donnes(i) == [{"id": "v3", "do": "focus"}]
    i.ordonne("vligne Courbe 12")
    assert donnes(i) == [{"id": "#Courbe", "do": "scroll", "line": 12}]
    i.ordonne("vefface Courbe")
    ordre, = donnes(i)
    assert (ordre["id"], ordre["do"]) == ("#Courbe", "clear"), ordre
    # Une commande qui reprend sa valeur initiale : 2,5.
    assert i.regle("v3", 9)[1]["ok"] is True
    i.attend(lambda p: p.valeurs.get("v3") == 9)
    i.ordonne("vremet consigne")
    i.attend(lambda p: p.valeurs.get("v3") == 2.5)
    # Une méthode que l'élément n'a pas, un panneau sans commande, rien de visé : aucun ordre.
    for ordre in ("vclavier Courbe", "vligne Cadran 1", "vefface consigne", "vremet Vide", "vremet Cadran", "vclavier -", "vclavier Ailleurs"):
        i.ordonne(ordre)
    i.etat()
    assert appels(i.dernier) == [], i.dernier
    i.ordonne("clavier v5")                                      # et ce qui suit part toujours
    assert donnes(i) == [{"id": "v5", "do": "focus"}]
    arrete(i)


def test_ses_methodes(lance):
    """Donner le clavier, montrer une ligne, effacer un graphe, remettre une commande à sa valeur initiale : l'ordre part à
    l'élément que l'ID désigne. Une méthode qu'il n'a pas ne lui en donne aucun ; ni un panneau sans commande, ni un texte vide."""
    verifie_methodes(lance)


# ----------------------------------------------------------------------------------------------------------------------
# Sans fenêtre
# ----------------------------------------------------------------------------------------------------------------------

def verifie_sans_fenetre(exe):
    ordres = "vd Cadran max 3;vD Cadran max;vclavier Cadran;vd Ailleurs max 3;vise Cadran;vD Perdu max;jamais"
    r = subprocess.run([exe, "--sans-fenetre", "--ordres=" + ordres], capture_output=True, text=True, timeout=60)
    assert (r.returncode, r.stderr) == (234, ""), (r.returncode, r.stderr)               # −22 : l'erreur sort du diagramme
    assert r.stdout.splitlines() == ["banc : départ", "fait vd Cadran max 3", "lu Cadran.max 3", "fait vD Cadran max", "fait vclavier Cadran", "fait vd Ailleurs max 3",
                                     "vise Cadran #Cadran, de l'élément « Cadran »", "fait vise Cadran", "banc : fin"], r.stdout


def test_sans_fenetre(banc):
    """Sans fenêtre, un réglage écrit se relit, et un ordre ne va nulle part. Un ID que rien ne porte arrête ce qui l'attendait :
    l'erreur porte le code −22."""
    verifie_sans_fenetre(banc)


# ----------------------------------------------------------------------------------------------------------------------
# Des fautes posées dans la source, que ces essais doivent voir
# ----------------------------------------------------------------------------------------------------------------------

FAUTES = [
    ("un texte vide est un ID", "    if (name.empty()) return none;\n", "", verifie_cible),
    ("un ID inconnu ne se dit pas", "    if (found == all.end())\n", "    if (found == all.end()) return none;\n    if (found == all.end())\n", verifie_cible),
    ("le dernier qui porte un nom l'emporte", "table().emplace(row.name, row);", "table()[row.name] = row;", verifie_cible),
    ("un réglage en est un autre", "        if (std::string(k.key) == key) return &k;\n", "        if (key) return &k;\n", verifie_lectures),
    ("une lecture ne rend pas la fiche", ".c_str(), designed<T>(k));", ".c_str(), T());", verifie_lectures),
    ("un booléen de la fiche est toujours faux", "return k.number != 0;", "return k.number > 1;", verifie_lectures),
    ("ce que l'élément n'a pas se lit autrement", ".get() : absent;", ".get() : T();", verifie_lectures),
    ("le réglage d'un autre emplacement", "(target.slot + \".\" + k.key)", "(target.name + \".\" + k.key)", verifie_ecritures),
    ("une méthode que l'élément n'a pas", "        if (m == method) return true;\n    return false;\n", "        if (m == method) return true;\n    return true;\n", verifie_methodes),
    ("le graphe s'efface sans ses variables", "method_clear(target.slot.c_str(), target.traced);", "method_scroll(target.slot.c_str(), -1);", verifie_methodes),
    ("une commande ne se remet pas", "!target.restored.empty()) method_reset(target.restored);", "target.restored.empty()) method_reset(target.restored);", verifie_methodes),
]


@pytest.mark.parametrize("nom,ancre,remplace,verification", FAUTES, ids=[f[0] for f in FAUTES])
def test_les_essais_voient_les_fautes(tmp_path, lance, nom, ancre, remplace, verification):
    """Chaque faute change un texte de fl_elements.h, qui s'y trouve exactement une fois ; la vérification nommée doit la voir."""
    with open(os.path.join(RESOURCES, "fl_elements.h"), encoding="utf-8") as f:
        source = f.read()
    assert source.count(ancre) == 1, (nom, source.count(ancre))
    d = tmp_path / "src"
    d.mkdir()
    for f in os.listdir(RESOURCES):
        if f.endswith((".h", ".cpp")):
            shutil.copyfile(os.path.join(RESOURCES, f), d / f)
    (d / "fl_elements.h").write_text(source.replace(ancre, remplace), encoding="utf-8")
    mutant = compile_(tmp_path, "mutant", "-O0", racine=str(d))

    def lanceur(*args, **k):
        return lance(*args, exe=mutant, **k)

    with pytest.raises((AssertionError, OSError, ValueError, KeyError, pytest.fail.Exception)):
        verification(lanceur)


def test_sous_asan_et_ubsan(banc_asan):
    """Les mêmes scénarios, le banc compilé avec ASan et UBSan : aucune erreur de mémoire ni comportement indéfini."""
    lances = []

    def lanceur(*args, **k):
        lances.append(Page(banc_asan, *args, **k))
        return lances[-1]

    try:
        for verification in (verifie_cible, verifie_lectures, verifie_ecritures, verifie_methodes):
            verification(lanceur)
        verifie_sans_fenetre(banc_asan)
        for i in lances:
            assert not [x for x in i.erreurs if "Sanitizer" in x or "runtime error" in x], i.erreurs
    finally:
        for i in lances:
            i.tue()
