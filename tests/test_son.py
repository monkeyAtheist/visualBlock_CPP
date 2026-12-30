"""La famille Son dans les VI (0.52) : le type « son », une valeur ; les seize blocs des groupes « Fichier », « Micro et
haut-parleur », « Créer et mesurer » et « Transformer » ; le WAV que les programmes écrivent, relu par scipy, et ceux
qu'écrit scipy, relus par les programmes ; les erreurs −17 (son) et −3 (fichier) ; un son dans une file, un cluster, une
variable globale ; ce que l'analyse refuse ; le format 37 des VI et le format 5 des types ; l'exemple DemoSon ; le
CMakeLists.txt du code généré.

Il n'y a pas de carte son ici. Les programmes jouent et enregistrent par le périphérique « null » du vrai ALSA, et par un
faux libasound.so.2 (tests/faux_alsa.cpp) qui note ce qu'il reçoit et donne un sinus par voie. WASAPI, la branche
Windows, s'essaie au plus près dans tests/test_son_transport.py.

    python3 -m pytest tests/test_son.py
"""
import json
import math
import os
import shutil
import subprocess

import pytest

from harness import ROOT, Server
from test_arrays import strict
from test_clusters import types_json
from test_core import cli, make_project, node, wire
from test_son_transport import avec_faux, faux, journal, raw_read  # noqa: F401 (faux : la fixture du faux ALSA)
from test_structures import generated, struct
from test_time_errors import frame
from test_variables import rd, var, wr
from test_web import Plan, essai, lance, valeurs

np = pytest.importorskip("numpy")
wavfile = pytest.importorskip("scipy.io.wavfile")

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as _f:
    _DATA = json.load(_f)

FAMILLE = [b for b in _DATA["blocks"] if b["category"] == "Son"]
GROUPES = {
    "Fichier": ["sound.read", "sound.write"],
    "Micro et haut-parleur": ["sound.devices", "sound.record", "sound.play", "sound.stop"],
    "Créer et mesurer": ["sound.generate", "sound.from_array", "sound.to_array", "sound.info", "sound.level"],
    "Transformer": ["sound.cut", "sound.join", "sound.gain", "sound.resample", "sound.stereo"],
}
LIBASOUND = any(os.path.exists(os.path.join(d, "libasound.so.2")) for d in ("/usr/lib/x86_64-linux-gnu", "/usr/lib64", "/usr/lib"))


def norm(y):
    """Ce que scipy lit, sur la pleine échelle de −1 à 1."""
    if y.dtype == np.uint8:
        return (y.astype(np.float64) - 128) / 128
    if y.dtype == np.int16:
        return y / 32768.0
    if y.dtype == np.int32:
        return y / 2147483648.0
    return y.astype(np.float64)


def flottant(texte):
    return float(texte.replace("−", "-").replace("∞", "inf"))


def construit(tmp_path, plan, variables=(), **projet):
    """Le projet du plan, compilé : le chemin de son exécutable."""
    nodes, wires, vs = plan.vi()
    d = make_project(str(tmp_path), {"Main": (nodes, wires, vs + list(variables))}, **projet)
    code, out = cli("build", d)
    assert code == 0, out
    return d, os.path.join(d, "build", "bin", "P")


def execute(exe, env=None, ok=True):
    r = subprocess.run([exe], capture_output=True, timeout=120, env=env)
    out = r.stdout.decode("utf-8") + r.stderr.decode("utf-8")
    assert (r.returncode == 0) == ok, out
    return r.stdout.decode("utf-8").splitlines(), out


# --- le catalogue ------------------------------------------------------------------------------------------------------

def test_catalogue():
    """La famille, après Vidéo : quatre groupes, dans l'ordre de la palette ; chaque bloc demande fl_sound.h et se décrit.
    Ce qui peut échouer le dit (−17, ou −3 pour le fichier) ; « Enregistrer un son » et « Jouer un son » attendent ;
    « Jouer un son » rend le son reçu, pour ordonner la suite."""
    categories = _DATA["categories"]
    assert categories[categories.index("Vidéo") + 1] == "Son"
    assert [b["id"] for b in FAMILLE] == [i for g in GROUPES.values() for i in g]
    assert list(dict.fromkeys(b["group"] for b in FAMILLE)) == list(GROUPES)
    for b in FAMILLE:
        assert b["includes"] == ['"fl_sound.h"'], b["id"]
        assert b["description"] and b["keywords"], b["id"]
        assert ("−17" in b["description"]) == (b["id"] != "sound.info"), b["id"]
        assert ("(code −3)" in b["description"]) == (b["id"] in ("sound.read", "sound.write")), b["id"]
    assert [b["id"] for b in FAMILLE if b.get("waits")] == ["sound.record", "sound.play"]
    joue = next(b for b in FAMILLE if b["id"] == "sound.play")
    assert [p["id"] for p in joue["outputs"]] == ["out"] and joue["outputs"][0]["type"] == "sound"
    formes = next(b for b in FAMILLE if b["id"] == "sound.generate")["inputs"][0]["values"]
    assert formes == ["sinus", "carré", "triangle", "dents de scie", "bruit blanc", "silence"]
    formats = next(b for b in FAMILLE if b["id"] == "sound.write")["inputs"][2]["values"]
    assert formats == ["16 bits", "24 bits", "32 bits flottants"]


# --- tous les blocs -------------------------------------------------------------------------------------------------------

def test_chaque_bloc_se_compile(tmp_path):
    """Le code de chaque bloc, tel que le catalogue l'écrit, se compile sans le moindre avertissement avec g++ et
    clang++, et après les macros de <windows.h> : un VI qui les contient tous, câblés au plus simple, et que l'on
    n'exécute pas. Les sons et les tableaux passent d'un bloc à l'autre."""
    nodes = [node("src", "sound.generate", 0, 0), node("tab", "sound.to_array", 0, 100)]
    wires = [wire("s1", ("src", "out"), ("tab", "sound"))]
    sources = {"sound": ("src", "out"), "f64[]": ("tab", "values")}
    for i, b in enumerate(FAMILLE):
        nid = f"b{i}"
        nodes.append(node(nid, b["id"], 300 + 240 * (i % 4), 40 + 160 * (i // 4)))
        for pin in b.get("inputs", []):
            if pin["type"] in sources:
                wires.append(wire(f"w{i}{pin['id']}", sources[pin["type"]], (nid, pin["id"])))
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    code, out = cli("build", d)
    assert code == 0, out
    strict(d)


# --- un programme -------------------------------------------------------------------------------------------------------

def test_creer_mesurer_transformer(tmp_path):
    """Un sinus stéréo généré, mesuré, écrit en WAV aux trois formats, relu ; ses voies en tableau, et retour ; extraire,
    mettre bout à bout (un son vide laisse l'autre), changer le volume, rééchantillonner, réunir en stéréo. Les WAV écrits
    se relisent par scipy. Un son se copie comme une valeur : le changer sur une branche du fil ne change pas l'autre."""
    chemins = {f: str(tmp_path / f"essai {f}.wav") for f in ("16 bits", "24 bits", "32 bits flottants")}
    p = Plan()
    g = p.bloc("sound.generate", form="sinus", frequency=441.0, amplitude=0.5, seconds=0.5, rate=44100.0, channels=2)
    p.affiche((g, "out"))
    niveau = p.bloc("sound.level", sound=(g, "out"))
    for pin in ("rms", "peak", "rmsDb", "peakDb"):
        p.sortie(pin, (niveau, pin))
    info = p.bloc("sound.info", sound=(g, "out"))
    for pin in ("rate", "channels", "samples", "seconds", "empty"):
        p.sortie("info " + pin, (info, pin))
    for fmt, chemin in chemins.items():
        w = p.bloc("sound.write", sound=(g, "out"), path=chemin, format=fmt)
        lu = p.bloc("sound.read", path=(w, "out"))
        p.sortie("relu " + fmt, (p.bloc("cmp.eq", x=(lu, "out"), y=(g, "out")), "out"))
        p.sortie("crête " + fmt, (p.bloc("sound.level", sound=(lu, "out")), "peak"))
    # Les voies en tableau : la gauche, et la moyenne ; un tableau en son.
    gauche = p.bloc("sound.to_array", sound=(g, "out"), channel=0)
    p.sortie("fe du tableau", (gauche, "rate"))
    ton = p.bloc("sig.tone", x=(gauche, "values"), fe=(gauche, "rate"))
    p.sortie("fréquence", (ton, "f"))
    mono = p.bloc("sound.from_array", values=(gauche, "values"), rate=(gauche, "rate"))
    p.sortie("mono", (p.bloc("sound.info", sound=(mono, "out")), "channels"))
    moyenne = p.bloc("sound.to_array", sound=(g, "out"), channel=-1)
    p.sortie("moyenne égale à la gauche", (p.bloc("cmp.eq", x=(moyenne, "values"), y=(gauche, "values")), "out"))
    # Transformer.
    p.sortie("partie", (p.bloc("sound.info", sound=(p.bloc("sound.cut", sound=(g, "out"), start=0.1, duration=0.2), "out")), "samples"))
    p.sortie("fin", (p.bloc("sound.info", sound=(p.bloc("sound.cut", sound=(g, "out"), start=0.4, duration=-1.0), "out")), "samples"))
    p.sortie("au-delà", (p.bloc("sound.info", sound=(p.bloc("sound.cut", sound=(g, "out"), start=5.0, duration=1.0), "out")), "samples"))
    bout = p.bloc("sound.join", first=(g, "out"), second=(g, "out"))
    p.sortie("bout à bout", (p.bloc("sound.info", sound=(bout, "out")), "seconds"))
    vide = p.pose(rd(p.suivant(), "e", 0, 0))
    p.sortie("vide", (p.bloc("sound.info", sound=(vide, "out")), "empty"))
    p.sortie("vide puis g", (p.bloc("cmp.eq", x=(p.bloc("sound.join", first=(vide, "out"), second=(g, "out")), "out"), y=(g, "out")), "out"))
    moins = p.bloc("sound.gain", sound=(g, "out"), gain=-6.020599913279624)
    p.sortie("moitié", (p.bloc("sound.level", sound=(moins, "out")), "peak"))
    p.sortie("crête après le gain", (p.bloc("sound.level", sound=(g, "out")), "peak"))
    p.sortie("égaux", (p.bloc("cmp.eq", x=(moins, "out"), y=(g, "out")), "out"))
    r = p.bloc("sound.info", sound=(p.bloc("sound.resample", sound=(g, "out"), rate=48000.0, channels=1), "out"))
    p.sortie("rééchantillonné", (r, "samples"))
    p.sortie("rééchantillonné fe", (r, "rate"))
    droite = p.bloc("sound.generate", form="carré", frequency=100.0, amplitude=0.25, seconds=1.0, rate=44100.0, channels=1)
    st = p.bloc("sound.info", sound=(p.bloc("sound.stereo", left=(mono, "out"), right=(droite, "out")), "out"))
    p.sortie("stéréo voies", (st, "channels"))
    p.sortie("stéréo durée", (st, "seconds"))
    d, exe = construit(tmp_path, p, [var("e", "son vide", "sound", "in")])
    lignes, out = execute(exe)
    v = valeurs(lignes)
    assert lignes[0] == "son de 0.5 s, 44100 Hz, stéréo", out
    assert flottant(v["rms"]) == pytest.approx(0.5 / math.sqrt(2), abs=1e-6) and flottant(v["peak"]) == pytest.approx(0.5, abs=1e-6), out
    assert flottant(v["rmsDb"]) == pytest.approx(-9.0309, abs=1e-3) and flottant(v["peakDb"]) == pytest.approx(-6.0206, abs=1e-3), out
    assert (v["info rate"], v["info channels"], v["info samples"], v["info seconds"], v["info empty"]) == ("44100", "2", "22050", "0.5", "false"), out
    assert (v["relu 16 bits"], v["relu 24 bits"], v["relu 32 bits flottants"]) == ("false", "false", "true"), out
    for fmt in chemins:
        assert flottant(v["crête " + fmt]) == pytest.approx(0.5, abs=1e-4), (fmt, out)
    assert v["fe du tableau"] == "44100" and flottant(v["fréquence"]) == pytest.approx(441, abs=0.01), out
    assert (v["mono"], v["moyenne égale à la gauche"]) == ("1", "true"), out
    assert (v["partie"], v["fin"], v["au-delà"], v["bout à bout"]) == ("8820", "4410", "0", "1"), out
    assert (v["vide"], v["vide puis g"]) == ("true", "true"), out
    assert flottant(v["moitié"]) == pytest.approx(0.25, abs=1e-6) and flottant(v["crête après le gain"]) == pytest.approx(0.5, abs=1e-6), out
    assert v["égaux"] == "false", out
    assert (v["rééchantillonné"], v["rééchantillonné fe"]) == ("24000", "48000"), out
    assert (v["stéréo voies"], v["stéréo durée"]) == ("2", "1"), out
    # scipy relit les fichiers : un sinus de 441 Hz, d'amplitude 0,5, sur les deux voies.
    t = np.arange(22050) / 44100
    attendu = 0.5 * np.sin(2 * np.pi * 441 * t)
    for fmt, (dtype, pas) in {"16 bits": (np.int16, 1 / 32768), "24 bits": (np.int32, 1 / 8388608), "32 bits flottants": (np.float32, 1e-7)}.items():
        rate, y = wavfile.read(chemins[fmt])
        assert rate == 44100 and y.dtype == dtype and y.shape == (22050, 2), fmt
        y = norm(y)
        assert np.abs(y[:, 0] - attendu).max() <= pas and np.array_equal(y[:, 0], y[:, 1]), fmt
    strict(d)


def test_wav_ecrits_par_scipy(tmp_path):
    """Des WAV écrits par scipy — PCM 8, 16 et 32 bits, flottants de 32 et 64 bits, de une à six voies — se lisent, et le
    programme les réécrit en flottants : scipy y retrouve les mêmes valeurs, et le programme leurs propriétés."""
    rng = np.random.default_rng(3)
    cas = {
        "u8": (rng.integers(0, 256, (800, 1)).astype(np.uint8), 8000),
        "s16": (rng.integers(-32768, 32768, (1000, 2)).astype(np.int16), 22050),
        "s32": (rng.integers(-2 ** 31, 2 ** 31, (500, 6)).astype(np.int32), 96000),
        "f32": (rng.uniform(-1, 1, (700, 2)).astype(np.float32), 48000),
        "f64": (rng.uniform(-1, 1, (300, 1)), 44100),
    }
    p = Plan()
    for nom, (x, fe) in cas.items():
        wavfile.write(tmp_path / f"{nom}.wav", fe, x if x.shape[1] > 1 else x[:, 0])
        lu = p.bloc("sound.read", path=str(tmp_path / f"{nom}.wav"))
        info = p.bloc("sound.info", sound=(lu, "out"))
        for pin in ("rate", "channels", "samples"):
            p.sortie(f"{nom} {pin}", (info, pin))
        p.bloc("sound.write", sound=(lu, "out"), path=str(tmp_path / f"relu {nom}.wav"), format="32 bits flottants")
    d, exe = construit(tmp_path, p)
    lignes, out = execute(exe)
    v = valeurs(lignes)
    for nom, (x, fe) in cas.items():
        assert (v[f"{nom} rate"], v[f"{nom} channels"], v[f"{nom} samples"]) == (str(fe), str(x.shape[1]), str(x.shape[0])), (nom, out)
        rate, y = wavfile.read(tmp_path / f"relu {nom}.wav")
        assert rate == fe and y.dtype == np.float32, nom
        y = y.reshape(len(y), -1).astype(np.float64)
        attendu = norm(x).reshape(len(x), -1)
        assert y.shape == attendu.shape and np.abs(y - attendu).max() <= 6e-8, nom


def test_erreurs(tmp_path):
    """Les erreurs d'un bloc Son : −17 (WAV qui ne se lit pas, format, forme ou réglage inconnu, voie absente, sons qui ne
    s'accordent pas, périphérique absent) ; −3 pour le fichier lui-même. Le message dit ce qui ne va pas."""
    (tmp_path / "texte.wav").write_text("ceci n'est pas un son", encoding="utf-8")
    (tmp_path / "ulaw.wav").write_bytes(b"RIFF\x2a\0\0\0WAVEfmt \x10\0\0\0\x07\0\x01\0\x40\x1f\0\0\x40\x1f\0\0\x01\0\x08\0data\x02\0\0\0\0\0")
    cas = []

    def un(code, attendu, construit_):
        plan = Plan(f"p{len(cas)}_")
        construit_(plan)
        cas.append((str(code), attendu, essai(len(cas), plan)))

    def sinus(p, fe=44100.0, voies=1):
        return (p.bloc("sound.generate", seconds=0.1, rate=fe, channels=voies), "out")

    absent = tmp_path / "absent.wav"
    un(-3, f"impossible de lire le fichier « {absent} » : introuvable", lambda p: p.bloc("sound.read", path=str(absent)))
    un(-17, f"le son « {tmp_path / 'texte.wav'} » ne se lit pas : ce n'est pas un fichier WAV", lambda p: p.bloc("sound.read", path=str(tmp_path / "texte.wav")))
    un(-17, "ne se lit pas : ce WAV est en µ-law : Filaire lit le PCM et le flottant", lambda p: p.bloc("sound.read", path=str(tmp_path / "ulaw.wav")))
    un(-17, "format de WAV inconnu : « 8 bits » (« 16 bits », « 24 bits » ou « 32 bits flottants »)",
       lambda p: p.bloc("sound.write", sound=sinus(p), path=str(tmp_path / "x.wav"), format="8 bits"))
    un(-3, "impossible d'écrire le son", lambda p: p.bloc("sound.write", sound=sinus(p), path=str(tmp_path / "nulle part" / "x.wav"), format="16 bits"))
    un(-17, "forme inconnue : « triangulaire » (sinus, carré, triangle, dents de scie, bruit blanc ou silence)",
       lambda p: p.bloc("sound.generate", form="triangulaire"))
    un(-17, "la fréquence d'échantillonnage d'un son est un nombre entier de hertz, de 1 à 1 000 000 (reçu 0)", lambda p: p.bloc("sound.generate", rate=0.0))
    un(-17, "un son a de 1 à 32 voies (reçu 40)", lambda p: p.bloc("sound.generate", channels=40))
    un(-17, "la durée d'un son est un nombre de secondes positif ou nul (reçu -2)", lambda p: p.bloc("sound.generate", seconds=-2.0))
    un(-17, "la voie 5 n'existe pas : ce son a 1 voie, la voie 0", lambda p: p.bloc("sound.to_array", sound=sinus(p), channel=5))
    un(-17, "la voie 2 n'existe pas : ce son a 2 voies, de 0 à 1 (−1 : leur moyenne)", lambda p: p.bloc("sound.to_array", sound=sinus(p, voies=2), channel=2))
    un(-17, "deux sons bout à bout ont la même fréquence d'échantillonnage : 44100 Hz et 8000 Hz",
       lambda p: p.bloc("sound.join", first=sinus(p), second=sinus(p, 8000.0)))
    un(-17, "la gauche et la droite ont la même fréquence d'échantillonnage : 44100 Hz et 8000 Hz",
       lambda p: p.bloc("sound.stereo", left=sinus(p), right=sinus(p, 8000.0)))
    un(-17, "« Rééchantillonner » : 0 garde la fréquence ou les voies ; une valeur négative n'a pas de sens",
       lambda p: p.bloc("sound.resample", sound=sinus(p), rate=-1.0, channels=0))
    un(-17, "le début d'une partie est un nombre de secondes positif ou nul (reçu -1)", lambda p: p.bloc("sound.cut", sound=sinus(p), start=-1.0, duration=1.0))
    un(-17, "la durée d'un enregistrement va de plus de 0 à 3600 secondes (reçu 0)", lambda p: p.bloc("sound.record", seconds=0.0))
    un(-17, "il n'y a pas de sortie numéro 99", lambda p: p.bloc("sound.play", sound=sinus(p), device="99"))
    un(-17, "l'entrée « micro de la lune » n'existe pas ; ALSA connaît :", lambda p: p.bloc("sound.record", seconds=0.1, device="micro de la lune"))
    d = make_project(str(tmp_path), {"Main": ([c[2] for c in cas], [])})
    lignes, out = lance(d)
    assert len(lignes) == 2 * len(cas), out
    for k, (code_, debut, _) in enumerate(cas):
        assert lignes[2 * k] == code_ and debut in lignes[2 * k + 1], (k, lignes[2 * k:2 * k + 2], debut)
    strict(d)


def test_son_vide(tmp_path):
    """Un son vide — l'entrée d'un VI principal, que rien ne remplit — se refuse, sauf à « Propriétés du son » (0 partout,
    « vide ? » vrai) et à « Mettre bout à bout » (l'autre son tel quel)."""
    for bloc, pins in (("sound.write", {"path": str(tmp_path / "x.wav"), "format": "16 bits"}), ("sound.gain", {"gain": 3.0}),
                       ("sound.play", {"device": "null", "wait": True}), ("sound.level", {}), ("sound.to_array", {"channel": 0})):
        p = Plan()
        p.bloc(bloc, sound=(p.pose(rd(p.suivant(), "e", 0, 0)), "out"), **pins)
        _, exe = construit(tmp_path / bloc, p, [var("e", "son", "sound", "in")])
        _, out = execute(exe, ok=False)
        assert "-17" in out and "le son est vide : aucun bloc ne l'a encore produit (« Lire un son », « Générer un son », « Enregistrer un son »…)" in out, (bloc, out)


# --- le micro et le haut-parleur ------------------------------------------------------------------------------------------

@pytest.mark.skipif(not LIBASOUND, reason="libasound.so.2 absent")
def test_alsa_null(tmp_path):
    """Le vrai ALSA de la machine et son périphérique « null » : la liste le donne ; un son s'y joue, en attendant la fin
    puis sans attendre (« Arrêter le son » le dit) ; un enregistrement en rend le silence, à la fréquence demandée."""
    p = Plan()
    liste = p.bloc("sound.devices")
    p.sortie("entrées", (liste, "inputs"))
    p.sortie("sorties", (liste, "outputs"))
    g = p.bloc("sound.generate", seconds=0.2)
    joue = p.bloc("sound.play", sound=(g, "out"), device="null", wait=True)
    p.sortie("joué", (p.bloc("sound.info", sound=(joue, "out")), "samples"))
    rec = p.bloc("sound.record", seconds=0.25, rate=22050.0, channels=1, device="null")
    info = p.bloc("sound.info", sound=(rec, "out"))
    p.sortie("enregistré", (info, "samples"))
    p.sortie("crête", (p.bloc("sound.level", sound=(rec, "out")), "peak"))
    _, exe = construit(tmp_path, p)
    lignes, out = execute(exe)
    v = valeurs(lignes)
    assert "null" in json.loads(v["entrées"]) and "null" in json.loads(v["sorties"]), out
    assert (v["joué"], v["enregistré"], v["crête"]) == ("8820", "5512", "0"), out


def test_faux_alsa(tmp_path, faux):
    """Contre le faux ALSA : la liste ; un son joué en attendant la fin (le faux reçoit ces échantillons, à cette fréquence,
    sur ces voies) ; un son de trois secondes joué sans attendre, arrêté par « Arrêter le son » (« jouait ? » vrai ; ALSA
    jette le reste), puis arrêté encore (faux) ; un enregistrement du « micro » : le sinus de 1 kHz du faux, mesuré par
    « Fréquence dominante ». Tout périphérique ouvert est fermé."""
    p = Plan()
    liste = p.bloc("sound.devices")
    p.sortie("entrées", (liste, "inputs"))
    p.sortie("sorties", (liste, "outputs"))
    g = p.bloc("sound.generate", form="triangle", frequency=300.0, amplitude=0.75, seconds=0.25, rate=32000.0, channels=2)
    joue = p.bloc("sound.play", sound=(g, "out"), device="casque", wait=True)
    long_ = p.bloc("sound.generate", seconds=3.0, rate=8000.0)
    fond = p.bloc("sound.play", sound=(long_, "out"), device="", wait=False)
    attente = p.bloc("time.wait", ms=200)
    stop = p.bloc("sound.stop")
    stop2 = p.bloc("sound.stop")
    p.sortie("jouait", (stop, "was"))
    p.sortie("jouait encore", (stop2, "was"))
    rec = p.bloc("sound.record", seconds=0.5, rate=48000.0, channels=1, device="micro")
    tab = p.bloc("sound.to_array", sound=(rec, "out"), channel=0)
    ton = p.bloc("sig.tone", x=(tab, "values"), fe=(tab, "rate"))
    p.sortie("fréquence", (ton, "f"))
    p.sortie("amplitude", (ton, "a"))
    nodes, wires, variables = p.vi()
    # L'ordre : jouer en attendant, puis sans attendre, attendre, arrêter deux fois, enregistrer (de gauche à droite).
    ordre = [joue, fond, attente, stop, stop2, rec]
    for n in nodes:
        if n["id"] in ordre:
            n["x"] = 2000 + 300 * ordre.index(n["id"])
    d = make_project(str(tmp_path), {"Main": (nodes, wires, variables)})
    code, out = cli("build", d)
    assert code == 0, out
    exe = os.path.join(d, "build", "bin", "P")
    env = avec_faux(faux, tmp_path, temps=1)
    lignes, out = execute(exe, env=env)
    v = valeurs(lignes)
    assert json.loads(v["entrées"]) == ["default", "hw:CARD=Faux,DEV=0", "micro_usb"], out
    assert json.loads(v["sorties"]) == ["default", "hw:CARD=Faux,DEV=0", "casque"], out
    assert (v["jouait"], v["jouait encore"]) == ("true", "false"), out
    assert flottant(v["fréquence"]) == pytest.approx(1000, abs=0.5) and flottant(v["amplitude"]) == pytest.approx(0.25, abs=0.01), out
    lignes_j = journal(tmp_path)
    assert [l for l in lignes_j if l.startswith("FAUTE")] == [], lignes_j
    ouverts = [l for l in lignes_j if l.startswith("open ")]
    assert ouverts == ["open casque 0 0", "open default 0 0", "open micro_usb 1 0"], lignes_j
    assert "drop default" in lignes_j and "drain casque" in lignes_j, lignes_j
    assert sum(l.startswith("close ") for l in lignes_j) == 3, lignes_j


def test_faux_alsa_ce_qui_est_joue(tmp_path, faux):
    """Ce que le faux reçoit d'un son joué en attendant la fin est ce son, échantillon pour échantillon."""
    w = tmp_path / "source.wav"
    t = np.arange(4000) / 16000
    x = np.stack([0.3 * np.sin(2 * np.pi * 500 * t), -0.2 * np.cos(2 * np.pi * 700 * t)], axis=1).astype(np.float32)
    wavfile.write(w, 16000, x)
    p = Plan()
    p.bloc("sound.play", sound=(p.bloc("sound.read", path=str(w)), "out"), device="", wait=True)
    _, exe = construit(tmp_path, p)
    execute(exe, env=avec_faux(faux, tmp_path))
    rate, ch, y = raw_read(str(tmp_path / "sortie.raw"))
    assert (rate, ch) == (16000, 2) and np.array_equal(y, x)


@pytest.mark.parametrize("scene,qui,attendu", [
    ({}, "occupe", "la sortie « occupe » est prise par un autre programme"),
    ({}, "interdit", "accès refusé à la sortie « interdit » : l'utilisateur doit être du groupe « audio »"),
    ({"sans_carte": 1}, "", "aucune sortie audio : ALSA n'ouvre pas « default » (aucune carte son ?)"),
    ({"debranche": 3}, "", "la sortie « default » ne répond plus : débranchée ?"),
])
def test_faux_alsa_refus(tmp_path, faux, scene, qui, attendu):
    """Les refus d'ALSA, en erreur −17 que la « Gestion d'erreur » attrape ; tout ce qui s'est ouvert est fermé."""
    p = Plan()
    p.bloc("sound.play", sound=(p.bloc("sound.generate", seconds=0.5), "out"), device=qui, wait=True)
    d = make_project(str(tmp_path), {"Main": ([essai(0, p)], [])})
    code, out = cli("build", d)
    assert code == 0, out
    lignes, out = execute(os.path.join(d, "build", "bin", "P"), env=avec_faux(faux, tmp_path, **scene))
    assert lignes[0] == "-17" and attendu in lignes[1], out
    assert [l for l in journal(tmp_path) if l.startswith("FAUTE")] == []


# --- une valeur : file d'attente, cluster, variable globale, VI principal -------------------------------------------------------

def test_file_cluster_et_globale(tmp_path):
    """Un son se range dans une file d'attente, dans le champ d'un cluster et dans une variable globale ; il s'y retrouve
    tel quel. « Afficher » un cluster montre son son."""
    p = Plan()
    s = p.bloc("sound.generate", seconds=0.25, rate=8000.0)
    q = p.bloc("sync.queue_obtain", element=(s, "out"), max=4, name="")
    put = p.bloc("sync.queue_put", queue=(q, "out"), value=(s, "out"), timeout=-1)
    take = p.bloc("sync.queue_take", queue=(put, "out"), timeout=-1)
    p.sortie("de la file", (p.bloc("cmp.eq", x=(take, "value"), y=(s, "out")), "out"))
    cl = p.bloc("bundle", {"type": "Prise", "items": ["s", "nom"]}, s=(s, "out"), nom="essai")
    p.affiche((cl, "out"))
    un = p.bloc("unbundle", {"type": "Prise", "items": ["s"]}, o=(cl, "out"))
    p.sortie("du cluster", (p.bloc("cmp.eq", x=(un, "s"), y=(s, "out")), "out"))
    p.fil((s, "out"), (p.pose(wr(p.suivant(), "g1", 0, 0)), "in"))
    lue = p.pose(rd(p.suivant(), "g1", 0, 0))
    p.sortie("de la globale", (p.bloc("sound.info", sound=(lue, "out")), "samples"))
    nodes, wires, variables = p.vi()
    types = [{"id": "t1", "kind": "cluster", "name": "Prise", "fields": [{"id": "s", "name": "son", "type": "sound"},
                                                                         {"id": "nom", "name": "nom", "type": "string", "default": ""}]}]
    d = types_json(make_project(str(tmp_path), {"Main": (nodes, wires, variables)}, globals=[{"id": "g1", "name": "dernier", "type": "sound"}]), types)
    lignes, out = lance(d)
    v = valeurs(lignes)
    assert lignes[0] == '{son: son de 0.25 s, 8000 Hz, mono, nom: "essai"}', out
    assert (v["de la file"], v["du cluster"], v["de la globale"]) == ("true", "true", "2000"), out
    assert "#include \"fl_sound.h\"" in generated(d, "fl_types.h") and "#include \"fl_sound.h\"" in generated(d, "fl_globals.cpp")
    strict(d)


# --- ce que l'analyse refuse -------------------------------------------------------------------------------------------------

def test_refus(tmp_path):
    """Pas de tableau de sons (« Construire un tableau », un tunnel indexé, « Vider la file ») ; pas d'ordre entre deux
    sons ; pas de constante de son (variable globale, constante de classe) ; pas de son sur une broche de nombre."""
    p = Plan()
    a = p.bloc("sound.generate")
    p.bloc("arr.build", e=(a, "out"))
    p.bloc("cmp.gt", x=(a, "out"), y=(a, "out"))
    p.bloc("num.add", x=(a, "out"), y=1)
    q = p.bloc("sync.queue_obtain", element=(a, "out"), max=0, name="")
    p.bloc("sync.queue_flush", queue=(q, "out"))
    nodes, wires, variables = p.vi()
    boucle = struct("l1", "for", 40, 400, 300, 200, tunnels=[("t1", "out", 40, "index")],
                    frames=[frame([node("in1", "sound.generate", 40, 40)], [wire("lw", ("in1", "out"), ("l1", "t1"))])])
    nodes.append(boucle)
    nodes.append(node("cnt", "const.i32", 0, 400, value=3))
    wires.append(wire("lc", ("cnt", "out"), ("l1", "n")))
    types = [{"id": "t1", "kind": "class", "name": "Alarme", "fields": [{"id": "k", "name": "bip", "type": "sound", "const": True}]}]
    d = types_json(make_project(str(tmp_path), {"Main": (nodes, wires, variables)},
                                globals=[{"id": "g1", "name": "fond", "type": "sound", "const": True}]), types)
    code, out = cli("check", d)
    assert code != 0, out
    for attendu in ("Un son ne forme pas de tableau : « Construire un tableau » en ferait un tableau de sons.",
                    "« Supérieur ? » ne s'applique pas à des sons : ils n'ont pas d'ordre.",
                    "Un son ne forme pas de tableau : « Vider la file » en ferait un tableau de sons.",
                    "Un son ne forme pas de tableau : désactivez l'indexation de ce tunnel de sortie",
                    "La variable globale « fond » ne peut pas être une constante : un son n'a pas de valeur à écrire",
                    "L'attribut « bip » de la classe « Alarme » est une constante : un son n'a pas de valeur à écrire."):
        assert attendu in out, (attendu, out)
    assert "reçu son" in out, out


# --- les formats --------------------------------------------------------------------------------------------------------------

def test_format_37_et_types_5(tmp_path):
    """Une variable de son (ou d'une file de sons), ou la broche d'un nœud de code qui en est un, fait un VI au format 37 ;
    des blocs Son seuls, non. Un champ de son fait un fichier de types au format 5. Un VI au format 40 n'est pas lu (le 38 est
    celui du VI générique, 0.55 ; le 39, celui du dictionnaire, 0.56)."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    with Server(workspace=str(tmp_path)) as srv:
        def lit():
            with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
                return json.load(f)["format"]

        for variables in ([var("v1", "bip", "sound")], [var("v1", "file", "queue<sound>")]):
            data = {"format": 1, "description": "", "variables": variables, "diagram": {"nodes": [], "wires": []}}
            assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
            assert lit() == 37
        code = node("n1", "code", 0, 0, title="", text="", inputs=[{"id": "i1", "name": "e", "type": "sound"}], outputs=[])
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": {"diagram": {"nodes": [code], "wires": []}}})[0] == 200
        assert lit() == 37
        data = {"diagram": {"nodes": [node("n1", "sound.generate", 0, 0), node("n2", "sound.gain", 200, 0)], "wires": [wire(1, ("n1", "out"), ("n2", "sound"))]}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        assert lit() < 35
        types = [{"id": "t1", "kind": "cluster", "name": "Prise", "fields": [{"id": "s", "name": "son", "type": "sound"}]}]
        assert srv.post("/api/project/types", {"project": "P", "types": types})[0] == 200
        with open(os.path.join(d, "types.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] == 5
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code_, out = cli("check", d)
    assert "plus récent que cette version de l'outil" in out, out


# --- l'exemple ------------------------------------------------------------------------------------------------------------------

def test_exemple_demoson(tmp_path):
    """DemoSon : un la de 440 Hz généré, écrit en WAV dans sorties/, relu et comparé ; son niveau, sa fréquence mesurée ;
    deux notes mises bout à bout et réunies en stéréo, écrites en WAV ; puis, s'il y a une carte son, la mélodie jouée et
    le micro enregistré — sans carte son, la « Gestion d'erreur » le dit, et le reste de l'exemple a marché."""
    d = tmp_path / "DemoSon"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoSon"), d)
    code, out = cli("check", str(d))
    assert code == 0 and "aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(str(d))
    v = valeurs(lignes)
    assert v["la 440"] == "son de 1 s, 44100 Hz, mono", out
    assert v["WAV relu identique"] == "true", out
    assert flottant(v["fréquence mesurée"]) == pytest.approx(440, abs=0.01), out
    assert flottant(v["niveau (dBFS)"]) == pytest.approx(-9.03, abs=0.01), out
    assert v["mélodie"] == "son de 2 s, 44100 Hz, stéréo", out
    for nom in ("la440.wav", "melodie.wav"):
        assert (d / "sorties" / nom).exists(), nom
    rate, y = wavfile.read(d / "sorties" / "melodie.wav")
    assert rate == 44100 and y.shape == (88200, 2)
    assert v["carte son"].startswith("pas de son : ") or v["carte son"].startswith("jouée ; le micro : "), out
    strict(str(d))


def test_cmake_du_code_genere(tmp_path):
    """Le CMakeLists.txt généré suffit à compiler l'exemple sans l'outil : le WAV et le transport sont dans ses sources ;
    les fils d'exécution (le son joué sans attendre), et la bibliothèque du chargement à la demande (ALSA) hors de
    Windows, dans ses bibliothèques."""
    if not shutil.which("cmake"):
        pytest.skip("cmake absent")
    d = tmp_path / "DemoSon"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoSon"), d)
    code, out = cli("gen", str(d))
    assert code == 0, out
    gen = d / "build" / "gen"
    cmake = (gen / "CMakeLists.txt").read_text(encoding="utf-8")
    assert "sound_codecs.cpp" in cmake and "sound_transport.cpp" in cmake and "Threads::Threads" in cmake, cmake
    assert "# Le son joué sans attendre a son fil à lui." in cmake and "if(NOT WIN32)\n  target_link_libraries(DemoSon PRIVATE ${CMAKE_DL_LIBS})" in cmake, cmake
    subprocess.run(["cmake", "-S", str(gen), "-B", str(gen / "out")], check=True, capture_output=True, timeout=300)
    subprocess.run(["cmake", "--build", str(gen / "out")], check=True, capture_output=True, timeout=600)
    r = subprocess.run([str(gen / "out" / "DemoSon")], capture_output=True, text=True, timeout=60, cwd=str(d))
    assert r.returncode == 0 and "WAV relu identique = true" in r.stdout, r.stdout + r.stderr
