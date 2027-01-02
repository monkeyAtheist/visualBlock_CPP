"""Tests du cœur par la ligne de commande : analyse, génération C++, compilation et exécution réelles.

    python3 -m pytest tests/test_core.py
"""
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import time

import pytest

from harness import BINARY, DEV_ARGS, ROOT


def cli(*args):
    # --dev juste après la sous-commande : tout ce qui suit « -- » appartient au programme exécuté.
    r = subprocess.run([BINARY, args[0], *DEV_ARGS, *args[1:]], capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def node(nid, typ, x=0, y=0, **props):
    n = {"id": nid, "type": typ, "x": x, "y": y}
    if props:
        n["props"] = props
    return n


def wire(i, src, dst):
    return {"id": f"w{i}", "from": list(src), "to": list(dst)}


def make_project(root, vis, main="Main", name="P", blocs=None, globals=None, legacy_globals=None):
    """Écrit un projet sur disque. vis : {nom: (nœuds, fils)} ou {nom: (nœuds, fils, variables)} ;
    globals : variables globales du projet (fichier globals.json) ; legacy_globals : les mêmes, là où
    la 0.4 les rangeait (clé « globals » de project.json)."""
    d = os.path.join(root, name)
    os.makedirs(d, exist_ok=True)
    manifest = {"format": 1, "name": name, "type": "exe", "main": main}
    if legacy_globals:
        manifest["globals"] = legacy_globals
    with open(os.path.join(d, "project.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False)
    if globals is not None:
        with open(os.path.join(d, "globals.json"), "w", encoding="utf-8") as f:
            json.dump({"format": 1, "variables": globals}, f, ensure_ascii=False)
    for vi_name, content in vis.items():
        data = {"format": 1, "description": "", "diagram": {"nodes": content[0], "wires": content[1]}}
        if len(content) > 2:
            data = {"format": 4, "description": "", "variables": content[2], "diagram": data["diagram"]}
        with open(os.path.join(d, vi_name + ".vi.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    for file_name, content in (blocs or {}).items():
        os.makedirs(os.path.join(d, "blocs"), exist_ok=True)
        with open(os.path.join(d, "blocs", file_name), "w", encoding="utf-8") as f:
            f.write(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False))
    return d


def run_project(tmp_path, vis, args=(), **kw):
    d = make_project(str(tmp_path), vis, **kw)
    code, out = cli("run", d, *(["--", *args] if args else []))
    return code, out, d


def program_output(out):
    """Lignes écrites par le programme (après la ligne « Exécutable : … »)."""
    lines = out.splitlines()
    idx = max(i for i, l in enumerate(lines) if l.startswith("Exécutable"))
    return lines[idx + 1:]


# --- exemples livrés ----------------------------------------------------------------------------

def test_exemples(tmp_path):
    for name in ("Demo", "DemoBlocsCpp"):
        shutil.copytree(os.path.join(ROOT, "examples", name), tmp_path / name)
    code, out = cli("run", str(tmp_path / "Demo"))
    assert code == 0, out
    assert program_output(out) == ["Moyenne = 9.75", "en dessous du seuil", "moyenne = 9.75"]

    code, out = cli("run", str(tmp_path / "Demo"), "--", "--x=20", "--y=30")
    assert program_output(out) == ["Moyenne = 25", "au-dessus du seuil", "moyenne = 25"]

    code, out = cli("run", str(tmp_path / "DemoBlocsCpp"))
    assert code == 0, out
    assert program_output(out) == ["hypoténuse = 5", "aire = 12", "périmètre = 14"]


def test_exemple_boucles(tmp_path):
    """Charge d'un circuit RC : boucle For (premiers points), boucle While (montée à 95 %), condition (verdict)."""
    shutil.copytree(os.path.join(ROOT, "examples", "DemoBoucles"), tmp_path / "DemoBoucles")
    code, out = cli("run", str(tmp_path / "DemoBoucles"))
    assert code == 0, out
    assert program_output(out) == [
        "0.25", "0.4875", "0.713125", "0.92746875", "1.1310953125",
        "Montée conforme", "tension atteinte (V) = 4.75752737375288", "pas nécessaires = 59",
    ]
    # Constante de temps doublée : deux fois plus de pas, la limite de 60 est dépassée.
    code, out = cli("run", str(tmp_path / "DemoBoucles"), "--", "--points=2", "--tau_ms=40")
    assert code == 0, out
    assert program_output(out)[:3] == ["0.125", "0.246875", "Montée trop lente"]
    assert program_output(out)[-1] == "pas nécessaires = 119"


def test_exemple_tableaux(tmp_path):
    """Contrôle d'une série de mesures : tunnels indexés, registre à décalage, blocs de tableau, sous-VI à tableau."""
    shutil.copytree(os.path.join(ROOT, "examples", "DemoTableaux"), tmp_path / "DemoTableaux")
    code, out = cli("run", str(tmp_path / "DemoTableaux"))
    assert code == 0, out
    assert program_output(out) == [
        "Série à reprendre",
        "moyenne (V) = 5.0625", "étendue (V) = 0.75",
        "écarts (V) = [0, 0.125, 0.125, 0.25, 0.25, 0.0625, 0.5, 0.0625]",
        "conformes = [true, true, true, true, true, true, false, true]",
        "hors tolérance = 1",
    ]
    # Une autre série, donnée en ligne de commande, et une tolérance plus large.
    code, out = cli("run", str(tmp_path / "DemoTableaux"), "--", "--mesures_V=5.5,4.5,5", "--tolerance_V=0.5")
    assert code == 0, out
    assert program_output(out) == [
        "Série conforme", "moyenne (V) = 5", "étendue (V) = 1", "écarts (V) = [0.5, 0.5, 0]", "conformes = [true, true, true]", "hors tolérance = 0",
    ]
    # Série vide : la boucle ne tourne pas, les tableaux de sortie sont vides.
    code, out = cli("run", str(tmp_path / "DemoTableaux"), "--", "--mesures_V=")
    assert program_output(out) == ["Série conforme", "moyenne (V) = 0", "étendue (V) = 0", "écarts (V) = []", "conformes = []", "hors tolérance = 0"]


def test_exemple_taches(tmp_path):
    """Deux voies d'un banc relevées en même temps, chacune dans sa tâche (0.29) : chaque tâche fait ses
    mesures, une par période, et rend leur moyenne ; le VI affiche un message pendant le relevé."""
    shutil.copytree(os.path.join(ROOT, "examples", "DemoTaches"), tmp_path / "DemoTaches")
    code, out = cli("run", str(tmp_path / "DemoTaches"))
    assert code == 0, out
    assert program_output(out) == ["Relevé des deux voies en cours…", "tension moyenne (V) = 5.02", "courant moyen (A) = 0.124"]
    code, out = cli("run", str(tmp_path / "DemoTaches"), "--", "--mesures=10", "--periode_ms=10")
    assert code == 0, out
    assert program_output(out) == ["Relevé des deux voies en cours…", "tension moyenne (V) = 5.045", "courant moyen (A) = 0.129"]
    # Chaque voie dure 5 × 40 ms : le programme, à peine plus de 200 ms, et non 400.
    exe = os.path.join(tmp_path, "DemoTaches", "build", "bin", "DemoTaches")
    durations = []
    for _ in range(3):
        start = time.monotonic()
        assert subprocess.run([exe], capture_output=True, timeout=20).returncode == 0
        durations.append(time.monotonic() - start)
    assert 0.19 < min(durations) < 0.36, durations


def test_exemple_instruments(tmp_path):
    """Un multimètre en réseau (0.30) : le simulateur de docs/, interrogé par le VI de l'exemple ; sans
    simulateur, l'ouverture échoue avec une erreur −7 qui le dit."""
    from faux_instrument import FauxInstrument   # noqa: E402
    shutil.copytree(os.path.join(ROOT, "examples", "DemoInstruments"), tmp_path / "DemoInstruments")
    # L'exemple vise 127.0.0.1:5025, où écoute le simulateur de docs/ ; un port peut-être pris rendrait
    # l'essai fragile : le VI vise plutôt un faux instrument qui répond comme le simulateur.
    spec = importlib.util.spec_from_file_location("simulateur", os.path.join(ROOT, "docs", "simulateur_instrument.py"))
    simulateur = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(simulateur)
    with FauxInstrument(lambda cmd: simulateur.answer(cmd.decode("ascii"))) as inst:
        main = tmp_path / "DemoInstruments" / "Main.vi.json"
        main.write_text(main.read_text(encoding="utf-8").replace('"port": 5025', f'"port": {inst.port}'), encoding="utf-8")
        code, out = cli("run", str(tmp_path / "DemoInstruments"))
        assert code == 0, out
        lines = program_output(out)
        assert lines[0] == "FILAIRE,SIMULATEUR,0001,0.30"
        assert re.fullmatch(r"tension moyenne \(V\) = 3\.(29|30|31)\d*", lines[1]), lines
        assert lines[2:] == ['dernière erreur = 0,"No error"', "points de la trace = 1000"]
        assert inst.commands == [b"*IDN?", b"CONF:VOLT:DC 10"] + [b"MEAS:VOLT:DC?"] * 5 + [b":WAV:DATA?", b"SYST:ERR?"]
    code, out = cli("run", str(tmp_path / "DemoInstruments"))
    assert code != 0 and "Erreur -7 : ouverture de l'instrument « 127.0.0.1:" in out, out


def test_exemple_reglages(tmp_path):
    """Les réglages d'un banc dans un fichier INI (0.31) : chaque clé lue a sa valeur par défaut, et
    chaque exécution compte un lancement de plus dans le même fichier, qui garde ses commentaires."""
    d = tmp_path / "DemoReglages"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoReglages"), d)
    original = (d / "reglages.ini").read_text(encoding="utf-8")
    for run in (1, 2):
        code, out = cli("run", str(d))
        assert code == 0, out
        assert program_output(out) == ["nom du banc = Banc de démonstration", "voies = 8", "gain = 2.5", "simulation = false",
                                       'sections = ["Banc", "Mesure", "Historique"]', f"lancements = {run}"]
    assert (d / "reglages.ini").read_text(encoding="utf-8") == original.replace("lancements = 0", "lancements = 2")
    from test_arrays import strict
    strict(str(d))


def test_exemple_json(tmp_path):
    """Les réglages d'un banc dans un fichier JSON (0.32) : chaque valeur lue a sa valeur par défaut ;
    chaque exécution compte un lancement de plus dans le même fichier, qui garde son indentation de
    quatre espaces et l'écriture de ses nombres, et écrit ses mesures dans un fichier qu'elle crée. Une
    réponse reçue en texte JSON se lit sans passer par un fichier."""
    d = tmp_path / "DemoJson"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoJson"), d)
    original = (d / "banc.json").read_text(encoding="utf-8")
    assert '"gain": 2.50' in original and not (d / "resultats.json").exists()
    for run in (1, 2):
        code, out = cli("run", str(d))
        assert code == 0, out
        assert program_output(out) == ['noms du premier niveau = ["banc", "historique"]', f"lancements = {run}",
                                       "nom du banc = Banc de démonstration", "voies = [1, 2, 4, 8]", "gain = 2.5", "simulation = false",
                                       "tension de la voie 2 = 3.29", "mesures reçues = 2"]
    assert (d / "banc.json").read_text(encoding="utf-8") == original.replace('"lancements": 0', '"lancements": 2')
    assert (d / "resultats.json").read_text(encoding="utf-8") == '{\n  "mesures": {\n    "unité": "V",\n    "tensions": [3.31, 3.29, 3.3, 3.32]\n  }\n}\n'
    from test_arrays import strict
    strict(str(d))


def test_exemple_synchro(tmp_path):
    """Une acquisition, un traitement et un affichage, chacun dans sa tâche (0.33) : une file d'attente porte
    les mesures, un jeton d'arrêt arrête l'acquisition et l'affichage, une section exclusive garde ensemble la
    somme et le nombre des mesures. Rien ne se perd : le traitement retire tout ce que l'acquisition dépose."""
    d = tmp_path / "DemoSynchro"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoSynchro"), d)
    for duree in (300, 600):
        code, out = cli("run", str(d), "--", f"--duree_ms={duree}", "--periode_ms=10")
        assert code == 0, out
        lines = program_output(out)
        assert len(lines) >= 3, lines   # au moins un affichage, puis les deux sorties
        assert all(re.fullmatch(r"\d+ mesures traitées, somme -?\d+\.\d\d", line) for line in lines[:-2]), lines
        count = int(lines[-2].split(" = ")[1])
        assert lines[-2] == f"mesures traitées = {count}" and lines[-1].startswith("moyenne = ")
        # Une mesure toutes les 10 ms pendant la durée : au moins la moitié, au plus une de plus par période.
        assert duree / 20 <= count <= duree / 10 + 2, (duree, count)
        # La moyenne est celle de 2 sin(i / 5) sur les mesures 0 … count - 1 : aucune n'est perdue ni doublée.
        expected = sum(2 * math.sin(i / 5) for i in range(count)) / count
        assert abs(float(lines[-1].split(" = ")[1]) - expected) < 1e-9, (lines[-1], expected)
    cpp = open(os.path.join(d, "build", "gen", "vi_Main.cpp"), encoding="utf-8").read()
    # Chaque tâche porte son nom (0.34) : il la désigne si le programme se bloque.
    assert 'flrt::Task task_a1("la tâche « Acquisition »", stop_obtain_n6, [&] {' in cpp
    assert 'flrt::Task task_c1("la tâche « Affichage »", stop_obtain_n6, [&] {' in cpp and 'flrt::Task task_b1("la tâche « Traitement »", [&] {' in cpp
    assert cpp.count("const flrt::Guard section_") == 2
    from test_arrays import strict
    strict(str(d))


def test_exemple_parallele(tmp_path):
    """Une mesure par voie, toutes les voies en même temps (0.34) : une boucle For aux tours parallèles, un fil
    d'exécution par tour. Le tunnel indexé rend les mesures dans l'ordre des voies ; le compteur atomique compte
    celles qui sortent de la tolérance ; le tout dure une mesure, pas huit."""
    d = tmp_path / "DemoParallele"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoParallele"), d)
    for voies, attente in ((8, 150), (5, 60)):
        code, out = cli("run", str(d), "--", f"--voies={voies}", f"--duree_d_une_mesure_ms={attente}")
        assert code == 0, out
        lines = program_output(out)
        assert len(lines) == 3 and lines[0].startswith("mesures = [") and lines[2].startswith("durée totale (ms) = "), lines
        mesures = [float(x) for x in lines[0][len("mesures = ["):-1].split(", ")]
        attendu = [2 * math.sin(0.7 * i) for i in range(voies)]
        assert len(mesures) == voies and all(abs(m - a) < 1e-12 for m, a in zip(mesures, attendu)), lines[0]
        assert lines[1] == f"hors tolérance = {sum(1 for a in attendu if abs(a) > 1.5)}"
        # Toutes les voies à la fois : la durée d'une mesure, et de quoi lancer les fils ; pas leur somme.
        total = int(lines[2].split(" = ")[1])
        assert attente <= total < attente * voies / 2, (attente, total)
    cpp = open(os.path.join(d, "build", "gen", "vi_Main.cpp"), encoding="utf-8").read()
    assert 'flrt::parallel_for(voies, -1, "un tour de la boucle For f1 du VI « Main »", [&](const int32_t i_f1) {' in cpp, cpp
    assert "flrt::Slots<double> turns_f1_t4(voies);   // tunnel de sortie indexé : une case par tour\n" in cpp
    assert "    const std::vector<double> tunnel_f1_t4 = turns_f1_t4.take();\n" in cpp
    from test_arrays import strict
    strict(str(d))


@pytest.mark.skipif(os.name == "nt" and not shutil.which("sort"), reason="« sort » absent")
def test_exemple_liaisons(tmp_path):
    """Deux liaisons (0.35). Synchrone : un programme lancé, « sort », reçoit trois lignes sur son entrée et les
    rend triées sur sa sortie. Asynchrone : un appareil simulé, dans une tâche, envoie trois mesures par TCP ;
    elles arrivent dans une file d'attente pendant que le diagramme continue, et se lisent ensuite."""
    d = tmp_path / "DemoLiaisons"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoLiaisons"), d)
    code, out = cli("run", str(d))
    assert code == 0, out
    assert program_output(out) == ['triées = ["abricot", "poire", "pomme"]', "code de sortie = 0", 'mesures = ["12.1 V", "12.4 V", "12.2 V"]'], out
    # Une autre commande, donnée en ligne de commande : le tri à l'envers. Rien n'est recompilé.
    code, out = cli("run", str(d), "--", "--commande=sort -r")
    assert code == 0 and "Déjà compilé" in out, out
    assert program_output(out)[0] == 'triées = ["pomme", "poire", "abricot"]', out
    # Une commande qui n'existe pas : l'interpréteur le dit sur la sortie d'erreur. Selon qui va le plus vite, le
    # VI lui a écrit ses lignes avant qu'il finisse (rien n'en revient, et son code de sortie n'est pas 0), ou
    # il a déjà fini, et l'écriture lève une erreur qui le dit.
    for _ in range(6):
        code, out = cli("run", str(d), "--", "--commande=filaire-commande-inconnue")
        lines = program_output(out)
        if code == 0:
            assert 'triées = ["", "", ""]' in lines and not any(l == "code de sortie = 0" for l in lines), out
        else:
            assert "Erreur -10 : le programme « filaire-commande-inconnue » ne lit plus son entrée ; la liaison est fermée (VI « Main », bloc n" in out, out
    exe = os.path.join(d, "build", "bin", "DemoLiaisons")
    for _ in range(10):
        r = subprocess.run([exe], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0 and r.stdout.splitlines() == ['triées = ["abricot", "poire", "pomme"]', "code de sortie = 0",
                                                               'mesures = ["12.1 V", "12.4 V", "12.2 V"]'], r.stdout + r.stderr
    cpp = open(os.path.join(d, "build", "gen", "vi_Main.cpp"), encoding="utf-8").read()
    assert 'flrt::Task task_a1("la tâche « Appareil simulé »", [&] {' in cpp, cpp
    assert 'flrt::link_write_line(process_start_n2, std::string("poire"), std::string("crlf"), (-1), ' in cpp
    assert "queue_take_n24" in cpp and "flrt::link_receive_to_queue(tcp_connect_n21, queue_obtain_n22, " in cpp
    from test_arrays import strict
    strict(str(d))


def test_exemples_avec_clang(tmp_path):
    shutil.copytree(os.path.join(ROOT, "examples", "DemoBlocsCpp"), tmp_path / "DemoBlocsCpp")
    code, out = cli("run", str(tmp_path / "DemoBlocsCpp"), "--toolchain", "clang")
    if "introuvable" in out:
        pytest.skip("clang++ absent")
    assert code == 0, out
    assert "hypoténuse = 5" in out


def test_cmake_du_code_genere(tmp_path):
    """Le CMakeLists.txt généré suffit à compiler le projet sans l'outil."""
    if not shutil.which("cmake"):
        pytest.skip("cmake absent")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoBlocsCpp"), tmp_path / "DemoBlocsCpp")
    code, out = cli("gen", str(tmp_path / "DemoBlocsCpp"))
    assert code == 0, out
    gen = tmp_path / "DemoBlocsCpp" / "build" / "gen"
    subprocess.run(["cmake", "-S", str(gen), "-B", str(gen / "out")], check=True, capture_output=True)
    subprocess.run(["cmake", "--build", str(gen / "out")], check=True, capture_output=True)
    r = subprocess.run([str(gen / "out" / "DemoBlocsCpp")], capture_output=True, text=True)
    assert "hypoténuse = 5" in r.stdout


def test_exemple_variables(tmp_path):
    """Contrôle d'un lot : une sortie relue et réécrite dans une boucle, des limites et un compteur globaux, partagés avec un sous-VI."""
    shutil.copytree(os.path.join(ROOT, "examples", "DemoVariables"), tmp_path / "DemoVariables")
    code, out = cli("run", str(tmp_path / "DemoVariables"))
    assert code == 0, out
    assert program_output(out) == ["Lot à reprendre", "défauts relevés = 2", "maximum (V) = 5.3"]
    code, out = cli("run", str(tmp_path / "DemoVariables"), "--", "--mesures_V=4.9,5.05,5.2")
    assert code == 0, out
    assert program_output(out) == ["Lot conforme", "défauts relevés = 0", "maximum (V) = 5.2"]
    gen = tmp_path / "DemoVariables" / "build" / "gen"
    assert sorted(os.listdir(gen)) == ["CMakeLists.txt", "fl_algebra.h", "fl_analysis.h", "fl_bytes.h", "fl_files.h", "fl_globals.cpp", "fl_globals.h", "fl_http.h", "fl_json.h", "fl_runtime.h", "fl_signal.h", "fl_sync.h",
                                       "fl_text.h", "main.cpp", "vi_Limites.cpp", "vi_Limites.h", "vi_Main.cpp", "vi_Main.h"]
    limites = (gen / "vi_Limites.cpp").read_text(encoding="utf-8")
    assert "    const bool ge_n4 = mesure_V >= flg::limite_basse_V;\n" in limites
    # Seul le cas Faux de la condition agit : « if (!…) », sans branche vide.
    assert "    if (!and_n6) {\n" in limites and "} else {" not in limites
    assert "        flg::defauts = inc_n10;\n" in limites


def test_exemple_sequence(tmp_path):
    """Séquence de test d'une alimentation : quatre cadres dans l'ordre, un fil du cadre 2 au cadre 3, condition
    sur une chaîne, boucle While « continuer si vrai », constantes du projet, trace réservée au mode Débogage."""
    d = str(tmp_path / "DemoSequence")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoSequence"), d)
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["Mise sous tension", "Mesure n° 1", "Tension dans la tolérance", "conforme = true"]
    code, out = cli("run", d, "--", "--mode=complet", "--tension=5.4")
    assert code == 0, out
    assert program_output(out) == ["Mise sous tension"] + [f"Mesure n° {k}" for k in range(1, 6)] + ["Tension hors tolérance", "conforme = false"]
    code, out = cli("run", d, "--", "--mode=inconnu")
    assert program_output(out)[1:4] == ["Mesure n° 1", "Mesure n° 2", "Mesure n° 3"]          # cas par défaut : trois points
    # En mode Débogage, le cadre Actif de la désactivation s'exécute.
    code, out = cli("run", d, "--debug")
    assert code == 0, out
    assert program_output(out) == ["Mise sous tension", "Mesure n° 1", "Relevé (V) : 5.1", "Tension dans la tolérance", "conforme = true"]
    gen = tmp_path / "DemoSequence" / "build" / "gen"
    main = (gen / "vi_Main.cpp").read_text(encoding="utf-8")
    assert [main.count(f"    {{   // cadre {k}\n") for k in (1, 2, 3, 4)] == [1, 1, 1, 1]
    assert "        if (mode == \"rapide\") {\n" in main and "        } else if (mode == \"complet\" || mode == \"long\") {\n" in main
    assert "            if (!lt_n21) break;\n" in main
    # Le nombre de points passe du cadre 2 au cadre 3 par un fil : une variable déclarée devant les cadres.
    assert "    int32_t passage_n1_t1{};   // passage vers les cadres suivants\n    {   // cadre 1\n" in main
    assert "        passage_n1_t1 = tunnel_n7_t1;\n    }\n    {   // cadre 3\n" in main
    assert "            const bool lt_n21 = inc_n10 < passage_n1_t1;\n" in main
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] == 6
    assert "#if defined(FL_DEBUG)\n" in main and "#else" not in main
    header = (gen / "fl_globals.h").read_text(encoding="utf-8")
    assert "inline constexpr double tolerance_basse_V = 4.75;   // « tolérance basse (V) » : 5 V − 5 %\n" in header
    from test_arrays import strict
    strict(d)


def test_exemple_cadence(tmp_path):
    """Relevé d'une tension à chaque période : une boucle cadencée dans le cadre « Essayer » d'une gestion
    d'erreur. La tension simulée monte de 50 mV par tour ; passé la limite, une erreur interrompt la série,
    « En cas d'erreur » l'affiche, « Dans tous les cas » coupe l'alimentation."""
    d = str(tmp_path / "DemoCadence")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoCadence"), d)
    exe = os.path.join(d, "build", "bin", "DemoCadence" + (".exe" if os.name == "nt" else ""))
    code, out = cli("run", d)
    assert code == 0, out
    assert program_output(out) == ["5", "5.05", "5.1", "5.15", "5.2", "5.25", "Arrêt : tension hors limites", "Alimentation coupée", "mesures conformes = 5"]

    def run(*options):
        start = time.monotonic()
        r = subprocess.run([exe, *options], capture_output=True, timeout=60)
        return r.returncode, r.stdout.decode("utf-8").splitlines(), r.stderr.decode("utf-8"), time.monotonic() - start

    # Sans erreur : trois relevés, donc deux périodes d'attente au moins. (Qu'il n'y en ait pas une de
    # plus se mesure de l'intérieur du programme, dans test_time_errors.py : vu d'ici, le temps de
    # lancement du programme s'y ajoute.)
    code, lines, err, seconds = run("--limite_V=6", "--mesures=3", "--periode_ms=150")
    assert (code, err) == (0, "")
    assert lines == ["5", "5.05", "5.1", "Alimentation coupée", "mesures conformes = 3"]
    assert 0.30 <= seconds < 5, seconds
    # L'erreur au sixième relevé, à la cadence : cinq périodes.
    code, lines, err, seconds = run("--periode_ms=60")
    assert (code, err) == (0, "") and lines[-3:] == ["Arrêt : tension hors limites", "Alimentation coupée", "mesures conformes = 5"]
    assert 0.30 <= seconds < 5, seconds
    # La limite déjà dépassée au premier relevé : l'erreur part du tour 0, sans attendre une période.
    code, lines, err, seconds = run("--limite_V=4", "--periode_ms=3000")
    assert (code, err) == (0, "") and lines == ["5", "Arrêt : tension hors limites", "Alimentation coupée", "mesures conformes = 0"]
    assert seconds < 2.5, seconds

    main = (tmp_path / "DemoCadence" / "build" / "gen" / "vi_Main.cpp").read_text(encoding="utf-8")
    assert "            flrt::Pacer cadence_n2;\n            for (;;) {\n                const int32_t i_n2 = cadence_n2.turn();\n" in main
    assert "                if (gt_n15) throw flrt::Error(2, std::string(\"tension hors limites\"), \"VI « Main », bloc n16\");\n" in main
    assert "                if (cadence_n2.done(mesures)) break;\n                cadence_n2.wait(periode_ms);\n            }\n        } catch (...) {   // en cas d'erreur\n" in main
    assert "    {   // dans tous les cas\n" in main and "    if (pending_n1) std::rethrow_exception(pending_n1);\n" in main
    with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] == 7
    from test_arrays import strict
    strict(d)
    strict(d, "-DFL_DEBUG")


# --- types et conversions -----------------------------------------------------------------------

def test_entiers_flottants_et_conversions(tmp_path):
    vis = {"Main": ([
        node("n1", "const.i32", 0, 0, value=7),
        node("n2", "const.i32", 0, 40, value=2),
        node("n3", "num.add", 100, 0),                       # I32 + I32 -> I32
        node("n4", "indicator", 200, 0, label="somme", dataType="auto"),
        node("n5", "num.div", 100, 80),                      # division flottante
        node("n6", "indicator", 200, 80, label="division", dataType="auto"),
        node("n7", "num.quotrem", 100, 160),                 # division entière
        node("n8", "indicator", 250, 160, label="quotient", dataType="auto"),
        node("n9", "indicator", 250, 200, label="reste", dataType="auto"),
        node("n10", "const.f64", 0, 300, value=2.5),
        node("n11", "num.mul", 100, 280),                    # I32 * DBL -> DBL
        node("n12", "indicator", 200, 280, label="produit", dataType="auto"),
        node("n13", "num.to_i32", 200, 340),                 # 17.5 -> 18 (arrondi au pair le plus proche)
        node("n14", "indicator", 300, 340, label="arrondi", dataType="auto"),
        node("n15", "indicator", 300, 400, label="forcé", dataType="i32"),   # DBL -> I32 par l'indicateur
    ], [
        wire(1, ("n1", "out"), ("n3", "x")), wire(2, ("n2", "out"), ("n3", "y")), wire(3, ("n3", "out"), ("n4", "in")),
        wire(4, ("n1", "out"), ("n5", "x")), wire(5, ("n2", "out"), ("n5", "y")), wire(6, ("n5", "out"), ("n6", "in")),
        wire(7, ("n1", "out"), ("n7", "x")), wire(8, ("n2", "out"), ("n7", "y")),
        wire(9, ("n7", "q"), ("n8", "in")), wire(10, ("n7", "r"), ("n9", "in")),
        wire(11, ("n1", "out"), ("n11", "x")), wire(12, ("n10", "out"), ("n11", "y")), wire(13, ("n11", "out"), ("n12", "in")),
        wire(14, ("n11", "out"), ("n13", "x")), wire(15, ("n13", "out"), ("n14", "in")),
        wire(16, ("n10", "out"), ("n15", "in")),
    ])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["somme = 9", "division = 3.5", "quotient = 3", "reste = 1", "produit = 17.5", "arrondi = 18", "forcé = 2"]

    cpp = open(os.path.join(d, "build", "gen", "vi_Main.cpp"), encoding="utf-8").read()
    assert "const int32_t add_n3 = 7 + 2;" in cpp
    assert "static_cast<double>(7) / static_cast<double>(2)" in cpp
    assert "flrt::quotient<int32_t>(7, 2)" in cpp
    assert "static_cast<double>(7) * 2.5" in cpp
    assert "force = flrt::to_i32(2.5);" in cpp


def test_division_entiere_par_zero_et_negatifs(tmp_path):
    def quotrem(x, y, base):
        return [
            node(f"c{base}", "const.i32", 0, base, value=x), node(f"d{base}", "const.i32", 0, base + 30, value=y),
            node(f"q{base}", "num.quotrem", 100, base),
            node(f"a{base}", "indicator", 250, base, label=f"q{base}", dataType="auto"),
            node(f"b{base}", "indicator", 250, base + 30, label=f"r{base}", dataType="auto"),
        ], [
            {"id": f"w{base}1", "from": [f"c{base}", "out"], "to": [f"q{base}", "x"]},
            {"id": f"w{base}2", "from": [f"d{base}", "out"], "to": [f"q{base}", "y"]},
            {"id": f"w{base}3", "from": [f"q{base}", "q"], "to": [f"a{base}", "in"]},
            {"id": f"w{base}4", "from": [f"q{base}", "r"], "to": [f"b{base}", "in"]},
        ]
    nodes, wires = [], []
    for x, y, base in ((5, 0, 100), (-7, 2, 200), (7, -2, 300)):
        n, w = quotrem(x, y, base)
        nodes += n
        wires += w
    code, out, _ = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    # Division par zéro : quotient 0, reste x. Sinon quotient arrondi vers -infini, reste du signe du diviseur.
    assert program_output(out) == ["q100 = 0", "r100 = 5", "q200 = -4", "r200 = 1", "q300 = -4", "r300 = -1"]


def test_chaines_accents_et_echappements(tmp_path):
    text = 'Température : 21,5 °C — "ok" \\ fin\tTAB'
    vis = {"Main": ([
        node("n1", "const.string", 0, 0, value=text),
        node("n2", "console.print", 200, 0),
        node("n3", "str.length", 200, 80),
        node("n4", "indicator", 400, 80, label="longueur (caractères)", dataType="auto"),
        node("n5", "const.f64", 0, 160, value=-3.25),
        node("n6", "num.neg", 100, 160),                    # -(-3.25) : le littéral négatif est parenthésé
        node("n7", "str.from_num", 200, 160),
        node("n8", "const.string", 0, 240, value="valeur : "),
        node("n9", "str.concat", 350, 200),
        node("n10", "console.print", 500, 200),
        node("n11", "const.bool", 0, 320, value=True),
        node("n12", "bool.not", 100, 320),
        node("n13", "console.print", 200, 320),
    ], [
        wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n1", "out"), ("n3", "s")), wire(3, ("n3", "out"), ("n4", "in")),
        wire(4, ("n5", "out"), ("n6", "x")), wire(5, ("n6", "out"), ("n7", "x")),
        wire(6, ("n8", "out"), ("n9", "a")), wire(7, ("n7", "out"), ("n9", "b")), wire(8, ("n9", "out"), ("n10", "x")),
        wire(9, ("n11", "out"), ("n12", "x")), wire(10, ("n12", "out"), ("n13", "x")),
    ])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    lines = program_output(out)
    # Depuis la 0.11, la longueur se compte en caractères : « é », « ° » et « — » en font un chacun.
    assert lines == [text, "false", "valeur : 3.25", f"longueur (caractères) = {len(text)}"]
    assert "-(-3.25)" in open(os.path.join(d, "build", "gen", "vi_Main.cpp"), encoding="utf-8").read()


def test_temps_et_aleatoire(tmp_path):
    """Sans fil entre eux, les blocs s'exécutent de gauche à droite : compteur, attente, compteur."""
    vis = {"Main": ([
        node("n1", "time.tick", 0, 0),
        node("n2", "const.i32", 0, 60, value=120), node("n3", "time.wait", 100, 60),
        node("n4", "time.tick", 300, 0),
        node("n5", "num.sub", 400, 0), node("n6", "const.i32", 400, 80, value=100), node("n7", "cmp.ge", 500, 20),
        node("n8", "indicator", 600, 20, label="attente respectée", dataType="auto"),
        node("n9", "num.random", 0, 200), node("n10", "const.f64", 0, 260, value=1), node("n11", "cmp.lt", 100, 200),
        node("n12", "const.f64", 0, 320, value=0), node("n13", "cmp.ge", 100, 280), node("n14", "bool.and", 200, 240),
        node("n15", "indicator", 300, 240, label="aléatoire dans [0, 1[", dataType="auto"),
    ], [
        wire(1, ("n2", "out"), ("n3", "ms")),
        wire(2, ("n4", "out"), ("n5", "x")), wire(3, ("n1", "out"), ("n5", "y")),
        wire(4, ("n5", "out"), ("n7", "x")), wire(5, ("n6", "out"), ("n7", "y")), wire(6, ("n7", "out"), ("n8", "in")),
        wire(7, ("n9", "out"), ("n11", "x")), wire(8, ("n10", "out"), ("n11", "y")),
        wire(9, ("n9", "out"), ("n13", "x")), wire(10, ("n12", "out"), ("n13", "y")),
        wire(11, ("n11", "out"), ("n14", "x")), wire(12, ("n13", "out"), ("n14", "y")), wire(13, ("n14", "out"), ("n15", "in")),
    ])}
    code, out, _ = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == ["attente respectée = true", "aléatoire dans [0, 1[ = true"]


def test_commandes_types_et_ligne_de_commande(tmp_path):
    vis = {"Main": ([
        node("n1", "control", 0, 0, label="nombre", dataType="i32", default=3),
        node("n2", "control", 0, 50, label="activé", dataType="bool", default=False),
        node("n3", "control", 0, 100, label="nom", dataType="string", default="monde"),
        node("n4", "control", 0, 150, label="gain", dataType="f64", default=1.5),
        node("n5", "indicator", 300, 0, label="nombre", dataType="auto"),      # même libellé qu'une commande
        node("n6", "indicator", 300, 50, label="activé ?", dataType="auto"),
        node("n7", "const.string", 100, 100, value="Bonjour "),
        node("n8", "str.concat", 200, 100),
        node("n9", "console.print", 350, 100),
        node("n10", "num.mul", 200, 160),
        node("n11", "indicator", 300, 170, label="résultat", dataType="auto"),
    ], [
        wire(1, ("n1", "out"), ("n5", "in")), wire(2, ("n2", "out"), ("n6", "in")),
        wire(3, ("n7", "out"), ("n8", "a")), wire(4, ("n3", "out"), ("n8", "b")), wire(5, ("n8", "out"), ("n9", "x")),
        wire(6, ("n1", "out"), ("n10", "x")), wire(7, ("n4", "out"), ("n10", "y")), wire(8, ("n10", "out"), ("n11", "in")),
    ])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    # Un nom, une variable : l'ancien indicateur « nombre », homonyme d'une commande, a été renommé à la lecture.
    assert program_output(out) == ["Bonjour monde", "nombre (sortie) = 3", "activé ? = false", "résultat = 4.5"]

    exe = os.path.join(d, "build", "bin", "P")
    r = subprocess.run([exe, "--nombre=10", "--active=true", "--nom=Filaire", "--gain=0.5"], capture_output=True, text=True)
    assert r.stdout.splitlines() == ["Bonjour Filaire", "nombre (sortie) = 10", "activé ? = true", "résultat = 5"]
    r = subprocess.run([exe, "--nombre=dix"], capture_output=True, text=True)
    assert r.returncode == 2 and "entier 32 bits attendu" in r.stderr
    r = subprocess.run([exe, "--help"], capture_output=True, text=True)
    assert "--gain" in r.stdout and "défaut : 1.5" in r.stdout

    h = open(os.path.join(d, "build", "gen", "vi_Main.h"), encoding="utf-8").read()
    assert "void vi_Main(int32_t nombre, bool active, const std::string& nom, double gain, int32_t& nombre_sortie, bool& active_out, double& resultat);" in h


def test_sous_vi_imbriques_et_valeurs_par_defaut(tmp_path):
    carre = ([
        node("n1", "control", 0, 0, label="x", dataType="f64", default=3),
        node("n2", "num.mul", 100, 0),
        node("n3", "indicator", 200, 0, label="x²", dataType="auto"),
    ], [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n1", "out"), ("n2", "y")), wire(3, ("n2", "out"), ("n3", "in"))])
    norme = ([
        node("n1", "control", 0, 0, label="a", dataType="f64", default=0),
        node("n2", "control", 0, 60, label="b", dataType="f64", default=0),
        node("n3", "subvi", 100, 0, vi="Carré"), node("n4", "subvi", 100, 60, vi="Carré"),
        node("n5", "num.add", 250, 20), node("n6", "num.sqrt", 320, 20),
        node("n7", "indicator", 400, 20, label="norme", dataType="auto"),
    ], [
        wire(1, ("n1", "out"), ("n3", "n1")), wire(2, ("n2", "out"), ("n4", "n1")),
        wire(3, ("n3", "n3"), ("n5", "x")), wire(4, ("n4", "n3"), ("n5", "y")),
        wire(5, ("n5", "out"), ("n6", "x")), wire(6, ("n6", "out"), ("n7", "in")),
    ])
    main = ([
        node("n1", "const.f64", 0, 0, value=3), node("n2", "const.f64", 0, 60, value=4),
        node("n3", "subvi", 100, 0, vi="Norme"),
        node("n4", "indicator", 250, 0, label="norme", dataType="auto"),
        node("n5", "subvi", 100, 150, vi="Carré"),             # entrée non câblée : valeur par défaut de la commande (3)
        node("n6", "indicator", 250, 150, label="défaut", dataType="auto"),
    ], [
        wire(1, ("n1", "out"), ("n3", "n1")), wire(2, ("n2", "out"), ("n3", "n2")), wire(3, ("n3", "n7"), ("n4", "in")),
        wire(4, ("n5", "n3"), ("n6", "in")),
    ])
    code, out, d = run_project(tmp_path, {"Carré": carre, "Norme": norme, "Main": main})
    assert code == 0, out
    assert program_output(out) == ["norme = 5", "défaut = 9"]
    assert sorted(f for f in os.listdir(os.path.join(d, "build", "gen")) if f.endswith(".cpp")) == ["main.cpp", "vi_Carre.cpp", "vi_Main.cpp", "vi_Norme.cpp"]


def test_vi_inutilise_en_erreur_ne_bloque_pas(tmp_path):
    ok = ([node("n1", "const.i32", 0, 0, value=1), node("n2", "console.print", 100, 0)], [wire(1, ("n1", "out"), ("n2", "x"))])
    broken = ([node("n1", "num.add", 0, 0)], [])
    code, out, d = run_project(tmp_path, {"Main": ok, "Brouillon": broken})
    assert code == 0, out
    assert "erreur [Brouillon / n1]" in out            # signalé, mais Main ne l'appelle pas
    assert program_output(out) == ["1"]
    assert not os.path.exists(os.path.join(d, "build", "gen", "vi_Brouillon.cpp"))


def test_fichiers_generes_perimes_retires(tmp_path):
    a = ([node("n1", "control", 0, 0, label="x", dataType="f64", default=1), node("n2", "indicator", 100, 0, label="y", dataType="auto")],
         [wire(1, ("n1", "out"), ("n2", "in"))])
    main = ([node("n1", "subvi", 0, 0, vi="A"), node("n2", "indicator", 150, 0, label="r", dataType="auto")], [wire(1, ("n1", "n2"), ("n2", "in"))])
    d = make_project(str(tmp_path), {"A": a, "Main": main})
    assert cli("gen", d)[0] == 0
    gen = os.path.join(d, "build", "gen")
    assert os.path.exists(os.path.join(gen, "vi_A.cpp"))
    # Main n'appelle plus A : ses fichiers disparaissent à la génération suivante.
    make_project(str(tmp_path), {"A": a, "Main": ([node("n1", "comment", 0, 0, text="vide")], [])})
    assert cli("gen", d)[0] == 0
    assert not os.path.exists(os.path.join(gen, "vi_A.cpp")) and not os.path.exists(os.path.join(gen, "vi_A.h"))


# --- diagnostics ----------------------------------------------------------------------------------

def check(tmp_path, vis, **kw):
    d = make_project(str(tmp_path), vis, **kw)
    code, out = cli("check", d)
    return code, out


def test_entree_non_cablee(tmp_path):
    code, out = check(tmp_path, {"Main": ([node("n1", "num.add", 0, 0)], [])})
    assert code == 1
    assert out.count("n'est pas câblée") == 2


def test_types_incompatibles(tmp_path):
    code, out = check(tmp_path, {"Main": ([
        node("n1", "const.string", 0, 0, value="a"), node("n2", "num.sqrt", 100, 0),
        node("n3", "const.bool", 0, 60, value=True), node("n4", "const.f64", 0, 100, value=1), node("n5", "cmp.eq", 100, 80),
        node("n6", "num.neg", 100, 160),
    ], [
        wire(1, ("n1", "out"), ("n2", "x")),
        wire(2, ("n3", "out"), ("n5", "x")), wire(3, ("n4", "out"), ("n5", "y")),
        wire(4, ("n3", "out"), ("n6", "x")),
    ])})
    assert code == 1
    assert "attendu flottant (DBL), reçu chaîne" in out
    assert "doivent être de même nature (booléen et flottant (DBL) reçus)" in out
    assert "attendu numérique, reçu booléen" in out


def test_boucle_de_cablage(tmp_path):
    code, out = check(tmp_path, {"Main": ([
        node("n1", "num.inc", 0, 0), node("n2", "num.inc", 100, 0), node("n3", "console.print", 200, 0),
    ], [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n1", "x")), wire(3, ("n2", "out"), ("n3", "x"))])})
    assert code == 1
    assert out.count("Boucle de câblage") == 2          # n1 et n2 ; n3 dépend de la boucle mais n'en fait pas partie


def test_recursion_et_sous_vi_absent(tmp_path):
    a = ([node("n1", "subvi", 0, 0, vi="B")], [])
    b = ([node("n1", "subvi", 0, 0, vi="A")], [])
    main = ([node("n1", "subvi", 0, 0, vi="A"), node("n2", "subvi", 0, 80, vi="Fantôme"), node("n3", "subvi", 0, 160, vi="Main")], [])
    code, out = check(tmp_path, {"A": a, "B": b, "Main": main})
    assert code == 1
    assert "Appel récursif" in out
    assert "Sous-VI introuvable : « Fantôme »" in out
    assert "Le sous-VI « A » contient des erreurs" in out


def test_libelles_et_blocs_inconnus(tmp_path):
    code, out = check(tmp_path, {"Main": ([
        node("n1", "control", 0, 0, label="x", dataType="f64", default=0),
        node("n2", "control", 0, 50, label="x", dataType="f64", default=0),
        node("n3", "control", 0, 100, label="  ", dataType="f64", default=0),
        node("n4", "indicator", 100, 0, label="sortie", dataType="auto"),
        node("n5", "pas.un.bloc", 100, 100),
    ], [])})
    assert code == 1
    # Les commandes et indicateurs des anciens VI sont devenus des variables : les messages parlent d'elles.
    assert "Deux variables portent le nom « x »." in out
    assert "Cette variable n'a pas de nom." in out
    assert "Le type de la variable « sortie » est indéterminé : câblez une écriture, ou précisez son type dans ses propriétés." in out
    assert "Bloc inconnu : « pas.un.bloc »" in out


def test_fils_invalides(tmp_path):
    code, out = check(tmp_path, {"Main": ([
        node("n1", "const.f64", 0, 0, value=1), node("n2", "const.f64", 0, 40, value=2), node("n3", "num.neg", 100, 0),
    ], [
        wire(1, ("n1", "out"), ("n3", "x")), wire(2, ("n2", "out"), ("n3", "x")),      # deux fils sur la même entrée
        wire(3, ("n1", "out"), ("n3", "zzz")), wire(4, ("n1", "out"), ("disparu", "x")),
    ])})
    assert code == 1
    assert "Plusieurs fils arrivent sur l'entrée" in out
    assert "une entrée qui n'existe pas" in out
    assert "un bloc qui n'existe plus" in out


def test_projet_sans_vi_principal(tmp_path):
    code, out = check(tmp_path, {"Autre": ([], [])}, main="Main")
    assert code == 1 and "Le VI principal « Main » n'existe pas" in out


def test_vi_illisible_signale(tmp_path):
    d = make_project(str(tmp_path), {"Main": ([], [])})
    with open(os.path.join(d, "Casse.vi.json"), "w", encoding="utf-8") as f:
        f.write("{ pas du json")
    code, out = cli("check", d)
    assert "Casse.vi.json : JSON invalide (ligne 1" in out


# --- blocs personnalisés ---------------------------------------------------------------------------

def test_bloc_personnalise_et_blocs_invalides(tmp_path):
    lib = {"format": 1, "library": "perso", "blocks": [
        {"id": "perso.triple", "name": "Triple", "category": "Perso",
         "inputs": [{"id": "x", "name": "x", "type": "num"}], "outputs": [{"id": "out", "name": "3x", "type": "num"}],
         "expr": "perso::triple<$T>($x)", "includes": ["\"perso.h\""]},
        {"id": "perso.borne", "name": "Borner", "category": "Perso",
         "inputs": [{"id": "x", "name": "x", "type": "f64"}, {"id": "max", "name": "max", "type": "f64", "default": 10}],
         "outputs": [{"id": "out", "name": "borné", "type": "f64"}],
         "params": [{"id": "min", "name": "Minimum", "type": "f64", "default": -1}],
         "code": ["$out = $x < $min ? $min : ($x > $max ? $max : $x);"]},
        {"id": "perso.casse", "name": "Cassé", "inputs": [], "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "$inconnu + 1"},
        {"id": "num.add", "name": "Doublon", "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "0.0"},
        {"id": "perso.deux", "name": "Deux", "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "1.0", "code": ["x"]},
        {"id": "var", "name": "Variable", "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "1.0"},
    ]}
    header = "#pragma once\nnamespace perso { template <typename T> T triple(T x) { return x * 3; } }\n"
    vis = {"Main": ([
        node("n1", "const.i32", 0, 0, value=14), node("n2", "perso.triple", 100, 0),
        node("n3", "indicator", 200, 0, label="triple", dataType="auto"),
        node("n4", "const.f64", 0, 80, value=99), node("n5", "perso.borne", 100, 80, min=0),
        node("n6", "indicator", 250, 80, label="borné", dataType="auto"),
    ], [
        wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "in")),
        wire(3, ("n4", "out"), ("n5", "x")), wire(4, ("n5", "out"), ("n6", "in")),
    ])}
    code, out, d = run_project(tmp_path, vis, blocs={"perso.blocks.json": lib, "perso.h": header})
    assert code == 0, out
    assert program_output(out) == ["triple = 42", "borné = 10"]
    assert "bloc « perso.casse » ignoré — gabarit : nom inconnu « $inconnu »" in out
    assert "bloc « num.add » ignoré — identifiant déjà utilisé" in out
    assert "bloc « perso.deux » ignoré — un bloc doit définir soit « expr », soit « code »" in out
    assert "bloc « var » ignoré — identifiant réservé" in out
    cpp = open(os.path.join(d, "build", "gen", "vi_Main.cpp"), encoding="utf-8").read()
    assert "perso::triple<int32_t>(14)" in cpp and '#include "perso.h"' in cpp


def test_erreur_de_compilation_d_un_bloc_remontee(tmp_path):
    lib = {"format": 1, "library": "perso", "blocks": [
        {"id": "perso.faux", "name": "Faux", "outputs": [{"id": "out", "name": "o", "type": "f64"}], "expr": "fonction_qui_n_existe_pas()"}]}
    vis = {"Main": ([node("n1", "perso.faux", 0, 0), node("n2", "console.print", 100, 0)], [wire(1, ("n1", "out"), ("n2", "x"))])}
    code, out, _ = run_project(tmp_path, vis, blocs={"perso.blocks.json": lib})
    assert code == 1
    assert "fonction_qui_n_existe_pas" in out and "Échec de la compilation" in out


# --- format des fichiers ---------------------------------------------------------------------------

def test_noms_de_vi_avec_espaces_et_accents(tmp_path):
    sub = ([node("n1", "control", 0, 0, label="entrée", dataType="f64", default=2), node("n2", "num.inc", 100, 0),
            node("n3", "indicator", 200, 0, label="sortie", dataType="auto")],
           [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "in"))])
    main = ([node("n1", "subvi", 0, 0, vi="Étape n°1 (été)"), node("n2", "indicator", 200, 0, label="résultat final", dataType="auto")],
            [wire(1, ("n1", "n3"), ("n2", "in"))])
    code, out, d = run_project(tmp_path, {"Étape n°1 (été)": sub, "Main": main}, name="Banc d'essai")
    assert code == 0, out
    assert program_output(out) == ["résultat final = 3"]
    assert os.path.exists(os.path.join(d, "build", "gen", "vi_Etape_ndeg1_ete.cpp"))
    assert os.path.exists(os.path.join(d, "build", "bin", "Banc_d_essai"))


# --- les noms que l'outil donne --------------------------------------------------------------------

# Les mots dont le générateur nomme ce qu'il ajoute au code d'un diagramme : « pending_n1 », « rank_valeurs ». Ce qui s'écrit en code
# est en anglais (docs/code-textuel.md, décision 23) : un mot neuf aussi, et il s'ajoute ici.
MOTS = """before cadence count elapsed elem end error event events fresh i input k late list n next object outputs parent passage pending
          rank reg section sel setting stop target task tunnel turns value""".split()


def test_les_mots_du_generateur():
    """Chaque mot que le générateur donne à une variable de son cru, relevé dans sa source, est dans la liste."""
    with open(os.path.join(ROOT, "src", "codegen.cpp"), encoding="utf-8") as f:
        source = f.read()
    appels = re.findall(r"\b(?:newVar|reserve)\((.*?)\);", source)
    assert len(appels) > 60, len(appels)
    lus = {mot.strip("_") for appel in appels for mot in re.findall(r'"([A-Za-z_]*)"', appel)} - {""}
    assert sorted(lus) == sorted(MOTS)
