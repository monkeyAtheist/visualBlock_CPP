"""La boucle cadencée telle qu'elle attend sous Windows, sur un banc d'essai simulé.

    python3 -m pytest tests/test_cadence.py

Rien n'est compilé pour Windows ici. La classe du runtime qui tient la cadence, flrt::Pacer, est
extraite telle quelle de resources/fl_runtime.h et compilée dans sa variante Windows contre une horloge
et un Sleep() simulés (cadence_sim.cpp), où un fil endormi ne se réveille que sur un battement de
l'horloge. On vérifie que chaque tour commence à l'heure, et ce que l'attente coûte au processeur.

Ce que ces tests ne disent pas : que le Sleep() de Windows se comporte comme celui du banc.
"""
import os
import shutil
import subprocess

import pytest

from harness import ROOT

RUNTIME = os.path.join(ROOT, "resources", "fl_runtime.h")
SIMULATOR = os.path.join(ROOT, "tests", "cadence_sim.cpp")
FLAGS = ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]


def extract(target):
    """Écrit la classe Pacer du runtime dans le fichier target, sans y changer autre chose que le nom
    de l'horloge."""
    with open(RUNTIME, encoding="utf-8") as f:
        source = f.read()
    start = source.index("class Pacer {")
    text = source[start:source.index("\n};\n", start) + 4]
    assert text.count("std::chrono::steady_clock") == 1
    assert text.count("#if defined(_WIN32)") >= 2, "la classe n'a plus de variante Windows"
    with open(target, "w", encoding="utf-8") as f:
        f.write(text.replace("std::chrono::steady_clock", "sim::vclock"))


@pytest.fixture(scope="module")
def bench(tmp_path_factory):
    """Le banc compilé, sans avertissement, par g++ et par clang++ ; celui de g++ sert aux mesures."""
    d = str(tmp_path_factory.mktemp("cadence"))
    extract(os.path.join(d, "pacer.inc"))
    built = None
    for compiler in ("g++", "clang++"):
        if not shutil.which(compiler):
            continue
        exe = os.path.join(d, "banc_" + compiler.replace("+", "x"))
        r = subprocess.run([compiler, *FLAGS, "-I", d, SIMULATOR, "-o", exe], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, f"{compiler} :\n{r.stderr}"
        built = built or exe
    if not built:
        pytest.skip("ni g++ ni clang++")
    return built


def measure(bench, model, tick, hiccup=0.0, work=0.0, spread=0.0, switch=None, stall=None):
    """Une ligne par période : (période, pire écart en ms, tours en retard, tours, % du temps éveillé,
    sommeils par tour)."""
    args = [bench, str(model), str(tick), str(hiccup), str(work), str(spread)]
    if switch is not None or stall is not None:
        args += [str(-1 if switch is None else switch), str(-1 if stall is None else stall)]
    r = subprocess.run(args, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    rows = [tuple(float(x) for x in line.split()) for line in r.stdout.splitlines()]
    assert len(rows) == 40 and all(len(row) == 6 for row in rows), r.stdout
    return rows


def row(rows, period):
    return next(r for r in rows if r[0] == period)


@pytest.mark.parametrize("model, tick", [(0, 15.625), (1, 15.625), (0, 10.0), (1, 2.0), (0, 1.0), (1, 1.0), (0, 0.5)])
def test_chaque_tour_commence_a_l_heure(bench, model, tick):
    """Quarante périodes de 1 ms à 1 s, trois départs chacune, 250 tours par départ : aucun tour ne
    commence en retard, que la période soit plus courte qu'un battement, qu'elle en soit un multiple
    exact ou qu'elle soit quelconque, et que l'échéance d'un sommeil se compte depuis le dernier
    battement ou depuis l'appel."""
    for period, worst, late, turns, _, _ in measure(bench, model, tick):
        assert turns == 750
        assert late == 0 and worst < 0.05, f"période {period} ms : {late} tours en retard, pire écart {worst} ms"


@pytest.mark.parametrize("model", [0, 1])
def test_contenu_de_duree_variable(bench, model):
    """Le contenu de chaque tour dure de 3 à 23 ms. Quand il dépasse la période, le tour suivant part
    aussitôt et la cadence repart de là : aucun écart. Sinon, le tour suivant commence à l'heure."""
    for period, worst, late, _, _, _ in measure(bench, model, 15.625, work=3.0, spread=20.0):
        assert late == 0 and worst < 0.05, f"période {period} ms : {late} tours en retard, pire écart {worst} ms"


def test_ce_que_coute_l_attente(bench):
    """Avec un battement de 15,6 ms, la boucle ne peut pas dormir quand la période est plus courte que
    la marge qu'elle garde : elle attend activement tout du long. Au-delà, elle n'attend activement
    que la fin de chaque période, une dizaine de millisecondes en moyenne. Avec un battement de 1 ms,
    presque plus rien."""
    coarse = measure(bench, 0, 15.625)
    for period in (1, 5, 10, 16):
        assert row(coarse, period)[4] > 99 and row(coarse, period)[5] == 0
    assert 35 < row(coarse, 20)[4] < 65
    assert 5 < row(coarse, 100)[4] < 15
    assert row(coarse, 1000)[4] < 3
    assert row(coarse, 100)[5] < 4, "pas plus de quelques sommeils par tour"
    fine = measure(bench, 0, 1.0)
    assert row(fine, 100)[4] < 3
    assert row(fine, 1000)[4] < 0.5
    # Rien n'a pu être mesuré tant que la période est plus courte que la marge supposée au départ.
    assert row(fine, 10)[4] > 99


def test_reveils_retardes(bench):
    """Un réveil sur cent est retardé de 1 à 5 ms : le tour qui le subit à la fin de son attente
    commence en retard, c'est inévitable, mais cela reste rare et ne s'installe pas."""
    for model in (0, 1):
        rows = measure(bench, model, 15.625, hiccup=0.01)
        late = sum(r[2] for r in rows)
        turns = sum(r[3] for r in rows)
        assert late < 0.005 * turns, f"{late} tours en retard sur {turns}"
        assert max(r[1] for r in rows) < 5.5


@pytest.mark.parametrize("model, tick", [(0, 15.625), (1, 15.625), (0, 1.0), (1, 2.0)])
def test_un_reveil_tres_retarde_ne_s_installe_pas(bench, model, tick):
    """Le vingtième sommeil de chaque départ se réveille 40 ms trop tard, une fois : la machine était
    occupée ailleurs. Ce tour-là commence en retard, c'est inévitable. Mais la marge que ce réveil a
    gonflée s'oublie : la boucle ne reste pas en attente active jusqu'à la fin, comme elle le ferait
    si elle prenait ce retard pour la durée d'un battement."""
    calm = measure(bench, model, tick)
    stalled = measure(bench, model, tick, stall=20)
    for before, after in zip(calm, stalled):
        period = before[0]
        if period < 20:
            continue                  # plus court que la marge du départ : la boucle n'y dort jamais
        assert after[2] <= 3, f"période {period} ms : {after[2]} tours en retard pour trois départs"
        assert after[4] < before[4] + 25, f"période {period} ms : éveillée {after[4]} % du temps, contre {before[4]} % sans ce réveil"


def test_un_sommeil_plus_long_que_prevu(bench):
    """Une horloge qu'aucun Windows connu n'a : le plus court des sommeils y dure deux battements, soit
    31 ms quand la boucle en suppose 16 au départ. Elle s'en aperçoit au premier sommeil : un tour en
    retard par départ, de moins d'un battement. Quand la période est trop courte pour qu'elle puisse
    mesurer ce battement, elle finit par oublier sa marge, se trompe de nouveau, et attend chaque fois
    deux fois plus longtemps avant de l'oublier : quatre tours en retard au plus sur 250."""
    for period, worst, late, turns, _, _ in measure(bench, 2, 15.625):
        assert late <= 12 and worst < 15.7, f"période {period} ms : {late} tours en retard sur {turns} pour trois départs, pire écart {worst} ms"
        if period >= 75:
            assert late <= 3, f"période {period} ms : {late} tours en retard pour trois départs"


def test_le_battement_change_en_route(bench):
    """Le battement passe de 1 ms à 15,6 ms au 300e sommeil : la marge apprise est alors bien trop
    courte. La boucle s'en aperçoit au premier sommeil qui déborde, et se recale en deux tours au plus
    par départ."""
    for model in (0, 1):
        for period, _, late, _, _, _ in measure(bench, model, 1.0, switch=300):
            assert late <= 6, f"période {period} ms : {late} tours en retard pour trois départs"
