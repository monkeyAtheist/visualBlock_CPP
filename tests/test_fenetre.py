"""La fenêtre d'un programme à IHM (0.61) : resources/ihm_transport.cpp, qui trouve Edge ou Chrome, y ouvre la page du
programme dans une fenêtre d'application, et sait quand elle se ferme.

Sa branche Windows ne s'exécute pas ici : le banc tests/banc_fenetre_windows.cpp la compile contre un faux Windows (son
registre, ses dossiers, CreateProcessW, ShellExecuteW, MessageBoxW) et dit ce qu'elle fait. Sa branche POSIX s'essaie pour
de bon : les navigateurs cherchés dans PATH, le dossier du profil, les options du navigateur. Ce que le programme en fait
(la fenêtre lancée, fermée, le navigateur par défaut) est dans tests/test_ihm_transport.py. Avec elle, deux règles de tout le
runtime : un fil ne se détache que derrière sa porte, une interface de Windows s'appelle par sa table.

    python3 -m pytest tests/test_fenetre.py
"""
import json
import os
import re
import shutil
import stat
import subprocess

import pytest

from harness import ROOT

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(HERE, "winstub")
SOURCE = os.path.join(RESOURCES, "ihm_transport.cpp")
BANC_WINDOWS = os.path.join(HERE, "banc_fenetre_windows.cpp")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]

faux_windows = pytest.mark.skipif(os.name == "nt", reason="le faux Windows remplace le vrai : sans objet sous Windows")
posix = pytest.mark.skipif(os.name == "nt", reason="la branche POSIX")

EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe"
CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"
LOCAL = "C:\\Users\\Jérôme\\AppData\\Local"
URL = "http://127.0.0.1:50123/?t=0123456789abcdef0123456789abcdef"
FIXES = "--no-first-run --no-default-browser-check --disable-sync --hide-crash-restore-bubble --disable-popup-blocking"
# Ce qui permet aux pages d'un programme de poser leurs fenêtres sur un autre écran que le leur, là où un navigateur range la réponse.
PERMISSION = '"profile":{"content_settings":{"exceptions":{"window_placement":{"http://127.0.0.1:*,*":{"setting":1}}}}}'

ATTENDU_WINDOWS = [
    # Trouver le navigateur : Edge, puis Chrome ; ce que l'utilisateur a inscrit, puis la machine ; puis les dossiers habituels.
    "rien=(aucun)",
    "inscrits_sans_fichier=(aucun)",
    f"chrome_seul=Google Chrome | {LOCAL}\\Google\\Chrome\\Application\\chrome.exe",
    f"edge_et_chrome=Microsoft Edge | {EDGE}",
    "edge_utilisateur=Microsoft Edge | D:\\Edge\\msedge.exe",
    "dossier_chrome=Google Chrome | C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    f"dossier_edge=Microsoft Edge | {LOCAL}\\Microsoft\\Edge\\Application\\msedge.exe",
    "impose_absent=(aucun)",
    "impose=nav.exe | E:\\Outils\\Mon Navigateur\\nav.exe",
    "nomme_inconnu=(aucun)",
    "nomme=brave | C:\\Brave\\brave.exe",
    "impose_long=entier",
    # Le dossier du profil.
    "profil_sans_dossier=(vide)",
    f"profil={LOCAL}\\Filaire\\IHM\\Banc_d_essai___n°2",
    f"profil_sans_nom={LOCAL}\\Filaire\\IHM\\programme",
    "profil_impose=D:\\profils\\essai",
    # Ouvrir la fenêtre : la ligne de commande, le profil créé dossier par dossier, son témoin de premier lancement.
    "ouverte=oui",
    f'ligne="{EDGE}" --app={URL} --user-data-dir={LOCAL}\\Filaire\\IHM\\Mon_banc {FIXES} --window-size=656,519',
    "dossiers_demandes=" + " ; ".join(["C:\\Users", "C:\\Users\\Jérôme", "C:\\Users\\Jérôme\\AppData", LOCAL, LOCAL + "\\Filaire", LOCAL + "\\Filaire\\IHM",
                                       LOCAL + "\\Filaire\\IHM\\Mon_banc"]),
    "profil_cree=oui",
    "temoin=oui",
    "avant_arret=rien",
    # La mettre au premier plan : la première fenêtre du navigateur qui se voit et n'appartient à aucune autre. Elle passe
    # au-dessus de toutes, puis redevient ordinaire, sauf si on la gardait au-dessus ; le clavier, Windows le donne ou non.
    # Plus rien une fois le navigateur arrêté.
    "devant_trop_tot=pas trouvée",
    "boite_trop_tot=aucune",
    "devant_sans_la_sienne=pas trouvée",
    "boite_sans_la_sienne=1",
    "boite=4",
    "devant_reduite=trouvée : rouverte 4, au-dessus 4, ordinaire 4, clavier 4",
    "devant=trouvée : au-dessus 4, ordinaire 4, clavier 4",
    "devant_epinglee=trouvée : clavier 5",
    "devant_notee=trouvée : clavier 5",
    "devant_notee_une_fois=trouvée : clavier 5",
    # Une autre fenêtre de la page, par son titre.
    "autre_la_principale=pas trouvée",
    "autre_d_un_autre=pas trouvée",
    "autre_suivie_de_son_nom=trouvée : au-dessus 6, ordinaire 6, clavier 6",
    "autre_par_son_titre=trouvée : rouverte 7, au-dessus 7, ordinaire 7, clavier 7",
    "autre_son_debut=pas trouvée",
    "autre_sans_titre=pas trouvée",
    "devant_disparue=trouvée : au-dessus 6, ordinaire 6, clavier 6",
    "boite_sur_la_sienne=6",
    "arret_dit=oui",
    "arrets=1",
    "devant_arretee=pas trouvée",
    "boite_arretee=6",
    "handles_ouverts=0",
    # Une seconde fois : le profil existe déjà ; le navigateur s'arrête de lui-même, il n'y a plus rien à arrêter.
    "ouverte_2=oui",
    f'ligne_2="{EDGE}" --app={URL} --user-data-dir={LOCAL}\\Filaire\\IHM\\Mon_banc {FIXES}',
    "temoin_2=non",
    "arret_2=oui",
    "arrets_2=1",
    "handles_ouverts_2=0",
    # Pas de dossier pour le profil : la fenêtre s'ouvre sans. Les options de FILAIRE_IHM_FLAGS suivent les autres.
    "ouverte_3=oui",
    f'ligne_3="{EDGE}" --app={URL} {FIXES} --un --deux=2',
    # La fenêtre au démarrage (0.62). Agrandie : --start-maximized, et plus de taille. En plein écran : le mode kiosque, que
    # Edge se fait dire à sa façon (l'adresse après --kiosk, et son genre de kiosque) et Chrome avec --app.
    "ouverte_agrandie=oui",
    f'ligne_agrandie="{EDGE}" --app={URL} --user-data-dir={LOCAL}\\Filaire\\IHM\\Mon_banc {FIXES} --start-maximized',
    "notee_agrandie=rien",
    "sans_permission=rien",
    # Si sa page en ouvre d'autres, que l'option agrandirait aussi : elle s'ouvre à sa taille, et s'agrandit quand sa page se présente.
    "ouverte_agrandie_seule=oui",
    f'ligne_agrandie_seule="{EDGE}" --app={URL} --user-data-dir={LOCAL}\\Filaire\\IHM\\Mon_banc {FIXES} --window-size=656,519',
    "notee_agrandie_seule=agrandie 6",
    # Ses fenêtres vont sur chaque écran : la permission est donnée d'avance dans le profil, sans rien y perdre.
    f"permission={{{PERMISSION}}}",
    *[ligne for nom, dite in (*[(cas, PERMISSION[:-1] + ',"name":"é"}}') for cas in ("ajoutee", "retenue")], ("refusee", "rien de changé"), ("tenue", "rien de changé"), ("sans_place", "rien de changé"))
      for ligne in (f"ouverte_{nom}=oui", f'ligne_{nom}="{EDGE}" --app={URL} --user-data-dir={LOCAL}\\Filaire\\IHM\\Mon_banc {FIXES} --window-size=656,519', f"notee_{nom}=agrandie 6",
                    f"permission_{nom}={dite}")],
    "ouverte_plein_edge=oui",
    f'ligne_plein_edge="{EDGE}" --kiosk {URL} --edge-kiosk-type=fullscreen --user-data-dir={LOCAL}\\Filaire\\IHM\\Mon_banc {FIXES}',
    "ouverte_plein_chrome=oui",
    f'ligne_plein_chrome="{CHROME}" --kiosk --app={URL} --user-data-dir={LOCAL}\\Filaire\\IHM\\Mon_banc {FIXES}',
    f"edge={EDGE} -> oui",
    "edge=D:\\Edge\\MSEDGE.EXE -> oui",
    "edge=/usr/bin/microsoft-edge-stable -> oui",
    f"edge={CHROME} -> non",
    "edge=C:\\Edge\\chrome.exe -> non",
    "edge= -> non",
    f"echec=impossible de lancer Microsoft Edge ({EDGE})",
    "aucun=aucun navigateur capable d'une fenêtre d'application (Microsoft Edge, Google Chrome ou Chromium) n'a été trouvé",
    "handles_ouverts_3=0",
    # Le navigateur par défaut.
    "defaut=oui",
    f"defaut_recu=open | {URL}",
    "defaut_sans=non",
    "defaut_introuvable=non",
    # Dire une erreur : une boîte de message quand personne ne lit la sortie d'erreur, et seulement alors.
    "boites=1",
    "boite=Mon banc | La fenêtre ne s'ouvre pas : é.",
    "boites_avec_sortie=1",
    "boites_avec_console=1",
    # Les guillemets d'une ligne de commande de Windows.
    "guillemets=simple -> simple",
    'guillemets= -> ""',
    'guillemets=avec espace -> "avec espace"',
    'guillemets=a"b -> "a\\"b"',
    "guillemets=fin\\ -> fin\\",
    'guillemets=fin espace\\ -> "fin espace\\\\"',
    'guillemets=a\\"b -> "a\\\\\\"b"',
    'guillemets=C:\\Program Files\\x\\ -> "C:\\Program Files\\x\\\\"',
    # Le nom du dossier d'un programme.
    "dossier=Banc -> Banc",
    "dossier=Mon banc -> Mon_banc",
    'dossier=a/b\\c:d*e?f"g<h>i|j -> a_b_c_d_e_f_g_h_i_j',
    "dossier=été à Noël -> été_à_Noël",
    "dossier=nom. -> nom",
    "dossier=.. -> programme",
    "dossier= -> programme",
    "dossier=    -> programme",
]


def compile_(d, name, sources, *flags, compiler="g++"):
    exe = os.path.join(str(d), name)
    r = subprocess.run([compiler, "-std=c++17", *flags, "-I", RESOURCES, "-o", exe, *sources, "-pthread"], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:5000]
    return exe


@faux_windows
def test_branche_windows(tmp_path):
    exe = compile_(tmp_path, "banc_windows", [BANC_WINDOWS], "-O1", "-g", *WARNINGS, "-I", WINSTUB)
    r = subprocess.run([exe], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, (r.stdout[-1500:], r.stderr[-1500:])
    lignes = r.stdout.splitlines()
    for attendu, lu in zip(ATTENDU_WINDOWS, lignes):
        assert lu == attendu
    assert len(lignes) == len(ATTENDU_WINDOWS)
    # Chaque erreur dite l'est aussi sur la sortie d'erreur, boîte de message ou non.
    assert r.stderr.splitlines() == ["Mon banc : La fenêtre ne s'ouvre pas : é.", "Mon banc : seconde", "Mon banc : troisième"]


@faux_windows
def test_branche_windows_sous_tsan_et_asan(tmp_path):
    """Le fil qui attend le navigateur et celui qui l'arrête ne se marchent pas dessus ; rien ne déborde, rien ne fuit."""
    for nom, options in (("tsan", ["-fsanitize=thread"]), ("asan", ["-fsanitize=address,undefined", "-fno-sanitize-recover=undefined"])):
        exe = compile_(tmp_path, "banc_" + nom, [BANC_WINDOWS], "-O1", "-g", *options, "-I", WINSTUB)
        r = subprocess.run([exe], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0 and r.stdout.splitlines() == ATTENDU_WINDOWS, (nom, r.stdout[-800:], r.stderr[-3000:])
        assert "Sanitizer" not in r.stderr and "runtime error" not in r.stderr, r.stderr[-3000:]


def test_les_deux_branches_se_compilent_sans_avertissement(tmp_path):
    """Conversions comprises, avec g++ et avec clang++ ; et les en-têtes se suffisent."""
    for compiler in ("g++", "clang++"):
        if not shutil.which(compiler):
            continue
        r = subprocess.run([compiler, "-std=c++17", *WARNINGS, "-Wsign-conversion", "-I", RESOURCES, "-fsyntax-only", SOURCE], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, (compiler, r.stderr[:3000])
        r = subprocess.run([compiler, "-std=c++17", *WARNINGS, "-Wsign-conversion", "-D_WIN32", "-I", RESOURCES, "-I", WINSTUB, "-fsyntax-only", SOURCE],
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, (compiler, "branche Windows", r.stderr[:3000])
        seul = tmp_path / "seul.cpp"
        seul.write_text('#include "ihm_transport.h"\nint main() { return fl::ihm::folderName("x").empty() ? 1 : 0; }\n', encoding="utf-8")
        r = subprocess.run([compiler, "-std=c++17", *WARNINGS, "-I", RESOURCES, "-fsyntax-only", str(seul)], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, (compiler, "en-tête seul", r.stderr[:3000])


# La branche POSIX, pour de bon : ce que la source dit d'un PATH, d'un HOME et d'options données.
BANC_POSIX = r"""
#include <cstdio>
#include <string>
#include <vector>

#include "ihm_transport.h"

int main(int argc, char** argv)
{
    const std::string what = argc > 1 ? argv[1] : "";
    if (what == "navigateur") {
        const fl::ihm::Browser b = fl::ihm::findBrowser();
        std::printf("%s|%s\n", b.name.c_str(), b.exe.c_str());
    } else if (what == "profil") {
        std::printf("%s\n", fl::ihm::profileDir(argc > 2 ? argv[2] : "").c_str());
    } else if (what == "options") {
        fl::ihm::WindowSettings w;
        w.url = "http://127.0.0.1:1/?t=x";
        w.width = argc > 3 ? std::atoi(argv[3]) : 0;
        w.height = argc > 4 ? std::atoi(argv[4]) : 0;
        const std::string start = argc > 5 ? argv[5] : "";
        w.start = start == "agrandie" ? fl::ihm::Start::Maximized : start == "plein" ? fl::ihm::Start::Fullscreen : fl::ihm::Start::Sized;
        const bool edge = fl::ihm::isEdge(fl::ihm::Browser{argc > 6 ? argv[6] : "", "x"});
        for (const std::string& a : fl::ihm::windowArguments(w, argc > 2 ? argv[2] : "", edge)) std::printf("%s\n", a.c_str());
    } else if (what == "ouvre") {
        fl::ihm::WindowSettings w;
        w.others = argc > 2;
        std::string error;
        std::printf("%d\n", fl::ihm::openWindow(fl::ihm::Browser{"/bin/true", "x"}, w, nullptr, error) ? 1 : 0);
    } else if (what == "defaut") {
        std::printf("%d\n", fl::ihm::openDefault(argc > 2 ? argv[2] : "") ? 1 : 0);
    } else if (what == "alerte") {
        fl::ihm::alert("Titre", "message");
    }
    return 0;
}
"""


@pytest.fixture(scope="module")
def banc_posix(tmp_path_factory):
    d = tmp_path_factory.mktemp("banc_fenetre")
    source = d / "banc.cpp"
    source.write_text("#include <cstdlib>\n" + BANC_POSIX, encoding="utf-8")
    return compile_(d, "banc", [str(source), SOURCE], "-O1", *WARNINGS)


def lance(exe, *args, env):
    base = {"PATH": "/usr/bin:/bin"}
    base.update(env)
    r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=60, env=base)
    assert r.returncode == 0, r.stderr
    return r.stdout.splitlines(), r.stderr.splitlines()


def programme(dossier, nom, texte="#!/bin/sh\nexit 0\n", executable=True):
    os.makedirs(dossier, exist_ok=True)
    chemin = os.path.join(dossier, nom)
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(texte)
    if executable:
        os.chmod(chemin, os.stat(chemin).st_mode | stat.S_IXUSR)
    return chemin


def test_aucun_fil_ne_se_detache_avant_d_avoir_commence():
    """Sous Windows, les fils de MinGW-w64 (winpthreads, jusqu'à son correctif d'octobre 2026) recyclent la fiche d'un fil que
    l'on détache alors qu'il a déjà fini : le fil créé juste après peut ne jamais tourner, ou planter le programme. Dans le
    runtime comme dans l'outil, un fil ne se détache donc qu'en trois endroits, derrière une porte qu'il attend pour
    commencer : fl::ihm::launchDetached, flrt::link_detail::launch_detached et fl::launchDetached. Tout autre détachement
    (std::thread(f).detach() comme jusqu'à la 0.61) est refusé ici ; tests/test_windows.py éprouve les trois sous Wine."""
    portes = {os.path.join("resources", "ihm_transport.cpp"), os.path.join("resources", "fl_link.h"), os.path.join("src", "http.cpp")}
    vus = {}
    for dossier in ("resources", "src"):
        for nom in sorted(os.listdir(os.path.join(ROOT, dossier))):
            if not nom.endswith((".h", ".cpp")) or nom == "embedded_assets.cpp":
                continue
            with open(os.path.join(ROOT, dossier, nom), encoding="utf-8") as f:
                lignes = f.read().split("\n")
            ici = [k for k, ligne in enumerate(lignes) if re.search(r"\bdetach\s*\(", ligne.split("//")[0])]
            if ici:
                vus[os.path.join(dossier, nom)] = (lignes, ici)
    assert set(vus) == portes, sorted(set(vus) ^ portes)
    for chemin, (lignes, ici) in sorted(vus.items()):
        assert len(ici) == 1, (chemin, [lignes[k].strip() for k in ici])
        k = ici[0]
        autour = "\n".join(lignes[k - 8:k + 8])
        # Le fil attend la porte avant de rien faire ; elle ne s'ouvre qu'après le détachement.
        assert lignes[k].strip() == "t.detach();", (chemin, lignes[k])
        assert re.search(r"std::thread t\(\[gate, run = std::move\(f\)\](\(\) mutable)? \{\n\s+while \(!gate->load\(\)\) std::this_thread::yield\(\);\n\s+run\(\);", autour), (chemin, autour)
        assert autour.index("t.detach();") < autour.rindex("gate->store(true);"), (chemin, autour)


def test_une_reponse_se_ferme_une_fois_lue():
    """Sur certains postes Windows, la fin d'une longue réponse se perd quand la fermeture de la liaison la suit de trop près. Ce
    que le runtime sert à une page ou à l'outil, et qui se ferme derrière sa réponse, passe donc par finishOnceRead ;
    tests/test_ihm_transport.py l'éprouve."""
    vus = {}
    for nom in sorted(os.listdir(RESOURCES)):
        if nom.endswith("_transport.cpp") and "Connection: close" in lue(nom):
            corps = re.search(r"\n( *)void respond\(.*?\n\1\}", lue(nom), re.S)[0]
            vus[nom] = (corps.count("link::finishOnceRead(stream, "), corps.count("stream.finish("))
    assert vus == {"debug_transport.cpp": (1, 0), "panel_transport.cpp": (1, 0)}


def test_aucun_thread_local_n_a_de_destructeur():
    """MinGW-w64 rend la mémoire des objets « thread_local » d'un fil qui finit avant d'appeler leurs destructeurs : le programme
    plante, ou se bloque, quand un autre fil l'a reprise. Le runtime n'en a donc que de simples valeurs, un nombre, un pointeur, un
    tampon fixe ; ce qui a un destructeur passe par flrt::per_thread. tests/test_windows.py éprouve la règle sous Wine."""
    trouves = {}
    for nom in sorted(os.listdir(RESOURCES)):
        if nom.endswith((".h", ".cpp")):
            for ligne in lue(nom).splitlines():
                m = re.search(r"\bthread_local\s+(.+?)\s*\w+\s*(?:=.*|\{\})?;", ligne.split("//")[0])
                if m:
                    trouves.setdefault(nom, []).append(m.group(1))
    assert trouves == {"debug_transport.cpp": ["Thread*"], "fl_events.h": ["bool"], "fl_export.h": ["ExportState"], "fl_runtime.h": ["T"]}
    assert "std::string" not in lue("fl_export.h").split("struct ExportState {")[1].split("};")[0]


def appels_perdus(dossier, texte):
    """Combien d'appels d'une interface de Windows g++ -O2 a remplacés par celui d'une méthode qui n'existe pas, dans cette source
    seule dans son objet, comme elle l'est dans un programme."""
    (dossier / "source.cpp").write_text(texte, encoding="utf-8")
    (dossier / "seule.cpp").write_text('#include <bits/stdc++.h>\n#define _WIN32 1\n#include "source.cpp"\n', encoding="utf-8")
    r = subprocess.run(["g++", "-std=c++17", "-O2", "-I", RESOURCES, "-I", WINSTUB, "-c", "seule.cpp", "-o", "seule.o"], cwd=dossier, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:4000]
    return subprocess.run(["objdump", "-dr", "seule.o"], cwd=dossier, capture_output=True, text=True, check=True).stdout.count("__cxa_pure_virtual")


def lue(nom):
    with open(os.path.join(RESOURCES, nom), encoding="utf-8") as f:
        return f.read()


INTERFACES = sorted(nom for nom in os.listdir(RESOURCES) if nom.endswith(".cpp") and re.search(r"virtual \w+ __stdcall", lue(nom)))


@faux_windows
@pytest.mark.parametrize("source", INTERFACES)
def test_les_interfaces_de_windows_s_appellent(tmp_path, source):
    """Le son, la caméra, le Bluetooth parlent à Windows par des interfaces COM, que le runtime déclare lui-même. Déclarées dans un
    espace anonyme, g++ voit que rien ne les réalise : à -O2, l'optimisation de tout programme livré, il remplace leurs appels par
    celui d'une méthode qui n'existe pas, et le programme s'arrête au premier. C'était le cas du son et de la caméra depuis leur
    arrivée (0.51, 0.52) ; à -O0 ou -O1, celle des essais, rien ne se voyait."""
    assert appels_perdus(tmp_path, lue(source)) == 0


@faux_windows
def test_une_interface_dans_un_espace_anonyme_se_voit(tmp_path):
    """L'essai précédent voit bien ce qu'il cherche : les interfaces du son, remises dans l'espace anonyme."""
    texte = lue("sound_transport.cpp")
    ouvre, referme = "// Les types de COM, tels que Windows les passe", "namespace {\n\ninline bool ok(Hr h) { return h >= 0; }\n"
    assert texte.count(ouvre) == 1 and texte.count(referme) == 1
    assert appels_perdus(tmp_path, texte.replace(ouvre, "namespace {\n" + ouvre).replace(referme, referme.replace("namespace {\n", ""))) > 0


@posix
def test_navigateur_cherche_dans_path(banc_posix, tmp_path):
    a, b = str(tmp_path / "a"), str(tmp_path / "b")
    os.makedirs(a)
    assert lance(banc_posix, "navigateur", env={"PATH": a})[0] == ["|"]
    # Chromium, puis Edge ; Chrome passe devant les deux, quel que soit l'ordre des dossiers.
    edge = programme(b, "microsoft-edge")
    assert lance(banc_posix, "navigateur", env={"PATH": a + ":" + b})[0] == ["Microsoft Edge|" + edge]
    chromium = programme(b, "chromium-browser")
    assert lance(banc_posix, "navigateur", env={"PATH": a + ":" + b})[0] == ["Chromium|" + chromium]
    chrome = programme(b, "google-chrome-stable")
    assert lance(banc_posix, "navigateur", env={"PATH": a + ":" + b})[0] == ["Google Chrome|" + chrome]
    # Un fichier de ce nom qui ne s'exécute pas, un dossier de ce nom : ce ne sont pas des navigateurs.
    programme(a, "google-chrome", executable=False)
    os.makedirs(os.path.join(a, "chromium"))
    assert lance(banc_posix, "navigateur", env={"PATH": a + ":" + b})[0] == ["Google Chrome|" + chrome]
    # Celui qu'on impose : un chemin, ou un nom cherché dans PATH ; introuvable, il n'y en a pas d'autre.
    mien = programme(b, "mon navigateur")
    assert lance(banc_posix, "navigateur", env={"PATH": a + ":" + b, "FILAIRE_IHM_BROWSER": mien})[0] == ["mon navigateur|" + mien]
    assert lance(banc_posix, "navigateur", env={"PATH": a + ":" + b, "FILAIRE_IHM_BROWSER": "mon navigateur"})[0] == ["mon navigateur|" + mien]
    assert lance(banc_posix, "navigateur", env={"PATH": a + ":" + b, "FILAIRE_IHM_BROWSER": "absent"})[0] == ["absent|"]
    assert lance(banc_posix, "navigateur", env={"PATH": a + ":" + b, "FILAIRE_IHM_BROWSER": os.path.join(a, "google-chrome")})[0] == ["google-chrome|"]


@posix
def test_dossier_du_profil(banc_posix):
    assert lance(banc_posix, "profil", "Mon banc", env={"HOME": "/home/ada"})[0] == ["/home/ada/.cache/filaire/ihm/Mon_banc"]
    assert lance(banc_posix, "profil", "Mon banc", env={"HOME": "/home/ada", "XDG_CACHE_HOME": "/cache"})[0] == ["/cache/filaire/ihm/Mon_banc"]
    assert lance(banc_posix, "profil", "été/..", env={"HOME": "/home/ada"})[0] == ["/home/ada/.cache/filaire/ihm/été_"]
    assert lance(banc_posix, "profil", "", env={"HOME": "/home/ada"})[0] == ["/home/ada/.cache/filaire/ihm/programme"]
    assert lance(banc_posix, "profil", "Banc", env={})[0] == [""]                      # nulle part où le mettre
    assert lance(banc_posix, "profil", "Banc", env={"HOME": "/h", "FILAIRE_IHM_PROFILE": "/ailleurs/p"})[0] == ["/ailleurs/p"]


@posix
def test_options_du_navigateur(banc_posix):
    fixes = FIXES.split()
    assert lance(banc_posix, "options", "/p/Banc", "656", "519", env={})[0] == ["--app=http://127.0.0.1:1/?t=x", "--user-data-dir=/p/Banc", *fixes, "--window-size=656,519"]
    assert lance(banc_posix, "options", "", "656", "519", env={})[0] == ["--app=http://127.0.0.1:1/?t=x", *fixes, "--window-size=656,519"]
    # Sans largeur ou sans hauteur : la taille que choisit le navigateur.
    assert lance(banc_posix, "options", "", "656", "0", env={})[0] == ["--app=http://127.0.0.1:1/?t=x", *fixes]
    assert lance(banc_posix, "options", "", "-5", "519", env={})[0] == ["--app=http://127.0.0.1:1/?t=x", *fixes]
    assert lance(banc_posix, "options", "", env={"FILAIRE_IHM_FLAGS": " --a=1\t --b  "})[0] == ["--app=http://127.0.0.1:1/?t=x", *fixes, "--a=1", "--b"]


@posix
def test_options_selon_la_fenetre_au_demarrage(banc_posix):
    """0.62. Agrandie : --start-maximized à la place de la taille. En plein écran : le mode kiosque, sans taille non plus ;
    Edge veut l'adresse après --kiosk et le genre de son kiosque, les autres --kiosk et --app."""
    fixes = FIXES.split()
    adresse = "http://127.0.0.1:1/?t=x"
    assert lance(banc_posix, "options", "/p", "656", "519", "agrandie", env={})[0] == ["--app=" + adresse, "--user-data-dir=/p", *fixes, "--start-maximized"]
    assert lance(banc_posix, "options", "", "0", "0", "agrandie", env={})[0] == ["--app=" + adresse, *fixes, "--start-maximized"]
    assert lance(banc_posix, "options", "/p", "656", "519", "plein", "/usr/bin/chromium", env={})[0] == ["--kiosk", "--app=" + adresse, "--user-data-dir=/p", *fixes]
    assert lance(banc_posix, "options", "/p", "656", "519", "plein", "/opt/google/chrome/google-chrome", env={})[0] == ["--kiosk", "--app=" + adresse, "--user-data-dir=/p", *fixes]
    for edge in ("/usr/bin/microsoft-edge", "/usr/bin/microsoft-edge-stable", "/opt/x/msedge"):
        assert lance(banc_posix, "options", "/p", "656", "519", "plein", edge, env={})[0] == ["--kiosk", adresse, "--edge-kiosk-type=fullscreen", "--user-data-dir=/p", *fixes]
    # Edge agrandi ou à sa taille : comme les autres.
    assert lance(banc_posix, "options", "", "656", "519", "agrandie", "/usr/bin/microsoft-edge", env={})[0] == ["--app=" + adresse, *fixes, "--start-maximized"]
    assert lance(banc_posix, "options", "", "656", "519", "", "/usr/bin/microsoft-edge", env={})[0] == ["--app=" + adresse, *fixes, "--window-size=656,519"]
    # Les options de FILAIRE_IHM_FLAGS suivent toujours les autres.
    assert lance(banc_posix, "options", "", "656", "519", "plein", env={"FILAIRE_IHM_FLAGS": "--a"})[0] == ["--kiosk", "--app=" + adresse, *fixes, "--a"]


@posix
def test_ses_fenetres_vont_sur_chaque_ecran(banc_posix, tmp_path):
    """Un navigateur garde les fenêtres d'une page sur leur écran, à moins que l'utilisateur ne lui permette davantage. Le programme dont
    la page en ouvre d'autres le permet d'avance aux siennes, dans son profil : un profil neuf, ou celui d'avant, dont rien d'autre ne
    change. Il ne touche ni à une réponse qui y est déjà, ni à un fichier qu'il ne comprend pas."""
    profil = tmp_path / "profil"
    prefs = profil / "Default" / "Preferences"

    def apres(avant, *autres):
        shutil.rmtree(profil, ignore_errors=True)
        if avant is not None:
            prefs.parent.mkdir(parents=True)
            prefs.write_text(avant, encoding="utf-8")
        assert lance(banc_posix, "ouvre", *autres, env={"FILAIRE_IHM_PROFILE": str(profil)})[0] == ["1"]
        assert not prefs.parent.exists() or os.listdir(prefs.parent) == ["Preferences"]
        return prefs.read_text(encoding="utf-8") if prefs.exists() else None

    assert (apres(None), apres('{"a":1}')) == (None, '{"a":1}')          # sa page n'en ouvre pas
    assert apres(None, "autres") == "{" + PERMISSION + "}"
    for avant in ("{}", ' { "a" : [ { "profile" : { } } ] } ', '{"profile":{}}', '{"profile":{"name":"Été"},"z":"profile"}', '{"profile":{"content_settings":{"pref_version":1}}}',
                  '{"profile":{"content_settings":{"exceptions":{"sound":{},"window_placement":{}}}},"zoom":{}}',
                  '{\n  "profile" : {\n    "content_settings" : { "exceptions" : { "window_placement" : { "https://a.fr:443,*" : { "setting" : 2 } } } }\n  }\n}\n',
                  '{"x":{"profile":{"content_settings":{}}},"y":["profile",{"profile":{}}],"profile":{"content_settings":{}}}', '{"a":"}\\"{\\\\","profile":{"b":"\\\\"}}'):
        attendu = json.loads(avant)
        attendu.setdefault("profile", {}).setdefault("content_settings", {}).setdefault("exceptions", {}).setdefault("window_placement", {})["http://127.0.0.1:*,*"] = {"setting": 1}
        lu = apres(avant, "autres")
        assert json.loads(lu) == attendu, (avant, lu)
        k = next(k for k in range(len(avant) + 1) if not lu.startswith(avant[:k + 1])) if not lu.startswith(avant) else len(avant)
        assert lu.endswith(avant[k:]), (avant, lu)                       # un morceau de plus, et rien d'autre
        assert apres(lu, "autres") == lu
    for avant in ("{" + PERMISSION.replace("1}", "2}") + "}", "", "[]", "pas du JSON", '{"profile":7}', '{"profile":{"name":"x"', '{"profile'):
        assert apres(avant, "autres") == avant


@posix
def test_navigateur_par_defaut_et_erreur(banc_posix, tmp_path):
    outils = str(tmp_path / "outils")
    recu = str(tmp_path / "recu")
    programme(outils, "xdg-open", '#!/bin/sh\nprintf \'%s\\n\' "$@" > "' + recu + '"\n')
    adresse = "http://127.0.0.1:1/?t=a b'c\"d"
    assert lance(banc_posix, "defaut", adresse, env={"PATH": outils + ":/usr/bin:/bin"})[0] == ["1"]
    for _ in range(200):
        if os.path.exists(recu) and os.path.getsize(recu):
            break
        import time
        time.sleep(0.01)
    with open(recu, encoding="utf-8") as f:
        assert f.read() == adresse + "\n"            # l'adresse arrive telle quelle : un argument, jamais du texte de script
    vide = str(tmp_path / "vide")
    os.makedirs(vide)
    assert lance(banc_posix, "defaut", adresse, env={"PATH": vide})[0] == ["0"]
    assert lance(banc_posix, "alerte", env={}) == ([], ["Titre : message"])
