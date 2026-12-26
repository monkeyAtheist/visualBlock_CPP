"""Le son des programmes générés (0.52), au plus près : fl::snd, sans Filaire autour.

  - le WAV écrit par fl::snd (tests/banc_son.cpp) en PCM 16 et 24 bits et en flottants, de une à huit voies, relu par
    scipy, par le module wave de Python et par FFmpeg ; ceux qu'écrit FFmpeg (PCM 8, 16, 24 et 32 bits, flottants de 32
    et 64 bits, WAVE_FORMAT_EXTENSIBLE, RF64), relus par fl::snd comme scipy les lit ; les blocs inconnus sautés, une
    taille de données nulle (une écriture interrompue) ; les formats refusés, et nommés ;
  - des WAV de toutes les sortes abîmés au hasard (tests/banc_son_fuzz.cpp), lus sous ASan et UBSan ;
  - les signaux de test, comme ceux de la famille Signal (numpy) ; le niveau ; les voies en tableau et retour ; extraire,
    mettre bout à bout, changer le volume, réunir en stéréo ; le rééchantillonnage, comparé aux sinus exacts (−90 dB),
    son filtre (ce qui dépasse la nouvelle fréquence de Nyquist disparaît, à −100 dB) et les voies ; les refus ;
  - ALSA sous Linux : contre le vrai libasound.so.2 et son périphérique « null » (jouer, enregistrer, lister), puis contre
    un faux (tests/faux_alsa.cpp, qui passe avant le vrai par LD_LIBRARY_PATH) : ce qui est joué, aux deux formats ; ce
    qui est enregistré ; le choix d'un périphérique ; les refus d'ALSA ; un débordement rattrapé, une sortie débranchée ;
    un son joué sans attendre, arrêté ; la discipline (tout périphérique fermé, les indications rendues, les messages
    d'ALSA tus) ; sous ASan et UBSan ; le faux voit ce qu'on retire ;
  - WASAPI sous Windows, contre un faux (tests/banc_son_windows.cpp) : la liste, les formats du mélange (flottants, 16
    bits, 24 bits dans 32 en WAVE_FORMAT_EXTENSIBLE sur six voies), jouer et enregistrer à la fréquence et aux voies
    voulues, un son joué sans attendre puis arrêté, une sortie débranchée en route, les paquets silencieux, les refus ; la
    discipline de COM ; sous ASan ; le faux voit ce qu'on retire ;
  - la compilation sans avertissement par g++ et clang++, et la branche Windows (contre les en-têtes factices) après les
    macros de <windows.h>.

    python3 -m pytest tests/test_son_transport.py
"""
import os
import shutil
import struct
import subprocess
import wave

import pytest

from harness import ROOT

np = pytest.importorskip("numpy")
wavfile = pytest.importorskip("scipy.io.wavfile")

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(HERE, "winstub")
CODECS = os.path.join(RESOURCES, "sound_codecs.cpp")
TRANSPORT = os.path.join(RESOURCES, "sound_transport.cpp")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]
FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def compile_(d, name, sources, *flags, compiler="g++"):
    exe = os.path.join(str(d), name)
    r = subprocess.run([compiler, "-std=c++17", *flags, "-I", RESOURCES, "-o", exe, *sources, "-pthread", "-ldl"], capture_output=True, text=True,
                       timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def banc(tmp_path_factory):
    return compile_(tmp_path_factory.mktemp("banc_son"), "banc_son", [os.path.join(HERE, "banc_son.cpp"), CODECS, TRANSPORT], "-O1", *WARNINGS)


def lance(exe, *args, env=None):
    r = subprocess.run([exe, *map(str, args)], capture_output=True, timeout=600, env=env)
    return r.returncode, r.stdout.decode("utf-8").strip(), r.stderr.decode("utf-8")


def raw_write(path, rate, x):
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x.reshape(-1, 1)
    with open(path, "wb") as f:
        f.write(struct.pack("<ii", rate, x.shape[1]) + np.ascontiguousarray(x).tobytes())


def raw_read(path):
    d = open(path, "rb").read()
    rate, ch = struct.unpack("<ii", d[:8])
    return rate, ch, np.frombuffer(d[8:], dtype=np.float32).reshape(-1, ch).copy()


def norm(y):
    """Ce que scipy lit, sur la pleine échelle de −1 à 1 (le 24 bits, scipy le range dans 32)."""
    if y.dtype == np.uint8:
        return (y.astype(np.float64) - 128) / 128
    if y.dtype == np.int16:
        return y / 32768.0
    if y.dtype == np.int32:
        return y / 2147483648.0
    return y.astype(np.float64)


def amplitude(x, fe, f):
    """L'amplitude de la composante de fréquence f (le produit par un sinus et un cosinus)."""
    t = np.arange(len(x)) / fe
    return 2 * abs(np.sum(x * np.exp(-2j * np.pi * f * t))) / len(x)


def tons(fe, n, frequences, a=0.3):
    t = np.arange(n) / fe
    return sum(a * np.sin(2 * np.pi * f * t) for f in frequences)


# --- le WAV ----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("fmt,bits,demi", [("16 bits", 16, 0.5 / 32768), ("24 bits", 24, 0.5 / 8388608), ("32 bits flottants", 32, 0.0)])
@pytest.mark.parametrize("voies,fe", [(1, 8000), (2, 44100), (6, 96000), (8, 48000)])
def test_wav_ecrit_relu(banc, tmp_path, fmt, bits, demi, voies, fe):
    """Écrit par fl::snd, relu par scipy, FFmpeg et le module wave (PCM de deux voies au plus) : les mêmes échantillons, à
    un demi-pas de quantification près ; WAVE_FORMAT_EXTENSIBLE au-delà de deux voies. Relu par fl::snd : de même."""
    rng = np.random.default_rng(voies * fe)
    x = rng.uniform(-1, 1, (fe // 10, voies)).astype(np.float32)
    x[0, 0], x[1, 0] = 1.0, -1.0   # la pleine échelle, écrêtée d'un pas en haut
    src, w = str(tmp_path / "x.raw"), str(tmp_path / "x.wav")
    raw_write(src, fe, x)
    assert lance(banc, "ecrire", src, fmt, w)[0] == 0
    rate, y = wavfile.read(w)
    y = norm(y).reshape(len(y), -1)
    assert rate == fe and y.shape == x.shape
    pas = 2.0 ** (1 - bits) if bits < 32 else 0.0
    assert np.abs(y - x).max() <= max(demi, 1e-9) + (pas if bits < 32 else 0), np.abs(y - x).max()
    tag = struct.unpack("<H", open(w, "rb").read(22)[20:22])[0]
    assert tag == (0xFFFE if voies > 2 else 3 if bits == 32 else 1)
    if FFPROBE:
        p = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_name,sample_rate,channels", "-of", "csv=p=0", w], capture_output=True,
                           text=True, timeout=60)
        codec = {"16 bits": "pcm_s16le", "24 bits": "pcm_s24le", "32 bits flottants": "pcm_f32le"}[fmt]
        assert p.stdout.strip() == f"{codec},{fe},{voies}", p.stdout + p.stderr
    if bits < 32 and voies <= 2:
        with wave.open(w, "rb") as wv:
            assert (wv.getnchannels(), wv.getsampwidth(), wv.getframerate(), wv.getnframes()) == (voies, bits // 8, fe, len(x))
    back = str(tmp_path / "b.raw")
    code, out, _ = lance(banc, "lire", w, back)
    assert (code, out) == (0, f"{fe} {voies} {len(x)}")
    _, _, z = raw_read(back)
    assert np.abs(z - y).max() <= 1e-7


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg absent")
@pytest.mark.parametrize("codec,voies,options", [
    ("pcm_u8", 1, []), ("pcm_s16le", 2, []), ("pcm_s24le", 2, []), ("pcm_s32le", 1, []), ("pcm_f32le", 2, []), ("pcm_f64le", 1, []),
    ("pcm_s16le", 6, []), ("pcm_s24le", 4, []), ("pcm_f32le", 8, []), ("pcm_s16le", 1, ["-rf64", "always"]),
    ("pcm_s16le", 2, ["-metadata", "title=essai", "-metadata", "artist=Filaire"]),
])
def test_wav_de_ffmpeg(banc, tmp_path, codec, voies, options):
    """Les WAV de FFmpeg, de tous les formats PCM et flottants, EXTENSIBLE, RF64, avec un bloc LIST : relus par fl::snd
    comme scipy les lit."""
    w = str(tmp_path / "f.wav")
    r = subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=0.3", "-ac", str(voies),
                        "-c:a", codec, *options, w], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    back = str(tmp_path / "b.raw")
    code, out, _ = lance(banc, "lire", w, back)
    assert (code, out) == (0, f"48000 {voies} 14400"), out
    _, _, x = raw_read(back)
    if "-rf64" in options:   # scipy ne lit pas le RF64 : le module wave non plus ; on compare au sinus
        assert np.abs(x[:, 0] - 0.125 * np.sin(2 * np.pi * 440 * np.arange(14400) / 48000)).max() < 2e-4
        return
    _, y = wavfile.read(w)
    y = norm(y).reshape(len(y), -1)
    assert x.shape == y.shape and np.abs(x - y).max() <= 1e-7


def wav_bytes(chunks, riff=b"RIFF"):
    body = b"WAVE" + b"".join(cid + struct.pack("<I", len(data) if size is None else size) + data + (b"\0" if len(data) % 2 else b"")
                              for cid, data, size in chunks)
    return riff + struct.pack("<I", len(body)) + body


def fmt_chunk(tag, ch, rate, bits, container=None, ext=None):
    container = container or bits
    block = ch * container // 8
    data = struct.pack("<HHIIHH", 0xFFFE if ext is not None else tag, ch, rate, rate * block, block, container)
    if ext is not None:
        valid, mask, sub = ext
        data += struct.pack("<HHI", 22, valid, mask) + struct.pack("<H", sub) + bytes([0, 0, 0, 0, 0x10, 0, 0x80, 0, 0, 0xaa, 0, 0x38, 0x9b, 0x71])
    return (b"fmt ", data, None)


def test_wav_particularites(banc, tmp_path):
    """Un bloc inconnu avant l'en-tête, un bloc de taille impaire (son octet de remplissage), 12 bits utiles dans un
    contenant de 16, une taille de données nulle (une écriture interrompue : jusqu'au bout du fichier) ou trop grande
    (coupée au fichier)."""
    def lit(data, nom):
        p = str(tmp_path / nom)
        open(p, "wb").write(data)
        code, out, _ = lance(banc, "lire", p, str(tmp_path / "b.raw"))
        return code, out, raw_read(str(tmp_path / "b.raw"))[2] if code == 0 else None

    s16 = struct.pack("<4h", 1000, -1000, 32767, -32768)
    code, out, x = lit(wav_bytes([(b"JUNK", b"abc", None), fmt_chunk(1, 1, 8000, 16), (b"data", s16, None)]), "impair.wav")
    assert (code, out) == (0, "8000 1 4") and np.allclose(x[:, 0], np.array([1000, -1000, 32767, -32768]) / 32768)
    # 12 bits utiles dans 16, cadrés à gauche comme le veut WAVE_FORMAT_EXTENSIBLE.
    s12 = struct.pack("<2h", 0x7FF0, -0x8000)
    code, out, x = lit(wav_bytes([fmt_chunk(1, 1, 8000, 16, ext=(12, 4, 1)), (b"data", s12, None)]), "douze.wav")
    assert (code, out) == (0, "8000 1 2") and np.allclose(x[:, 0], [0x7FF0 / 32768, -1.0])
    for taille, nom in ((0, "nulle"), (1 << 30, "grande")):
        code, out, x = lit(wav_bytes([fmt_chunk(1, 2, 8000, 16), (b"data", s16, taille)]), nom + ".wav")
        assert (code, out) == (0, "8000 2 2"), (nom, out)


@pytest.mark.parametrize("donnees,attendu", [
    (b"RIFF\x04\0\0\0WAVE", "ECHEC: le WAV est abîmé : pas d'en-tête de format (« fmt »)"),
    (b"OggS" + bytes(40), "ECHEC: ce n'est pas un fichier WAV"),
    (wav_bytes([fmt_chunk(1, 1, 8000, 16)]), "ECHEC: le WAV est abîmé : pas de données (« data »)"),
    (wav_bytes([fmt_chunk(7, 1, 8000, 8), (b"data", b"\0\0", None)]), "ECHEC: ce WAV est en µ-law : Filaire lit le PCM et le flottant"),
    (wav_bytes([fmt_chunk(6, 1, 8000, 8), (b"data", b"\0\0", None)]), "ECHEC: ce WAV est en A-law : Filaire lit le PCM et le flottant"),
    (wav_bytes([fmt_chunk(0x55, 2, 44100, 16), (b"data", b"\0\0\0\0", None)]), "ECHEC: ce WAV est compressé (format 85) : Filaire lit le PCM et le flottant"),
    (wav_bytes([fmt_chunk(3, 1, 8000, 16), (b"data", b"\0\0", None)]), "ECHEC: ce WAV a des flottants de 16 bits : Filaire lit ceux de 32 et 64 bits"),
    (wav_bytes([fmt_chunk(1, 1, 8000, 48), (b"data", bytes(6), None)]), "ECHEC: ce WAV a des échantillons de 48 bits : Filaire lit ceux de 8 à 32 bits"),
    (wav_bytes([fmt_chunk(1, 0, 8000, 16), (b"data", bytes(4), None)]), "ECHEC: le WAV est abîmé : 0 voies"),
    (wav_bytes([fmt_chunk(1, 1, 0, 16), (b"data", bytes(4), None)]), "ECHEC: le WAV est abîmé : fréquence d'échantillonnage de 0 Hz"),
    (wav_bytes([(b"fmt ", struct.pack("<HHIIHH", 1, 2, 8000, 32000, 3, 16), None), (b"data", bytes(4), None)]),
     "ECHEC: le WAV est abîmé : taille d'échantillon incohérente"),
    (wav_bytes([(b"fmt ", struct.pack("<HHIIHH", 0xFFFE, 1, 8000, 16000, 2, 16) + struct.pack("<HHI", 22, 16, 4) + bytes(16), None),
                (b"data", bytes(4), None)]), "ECHEC: ce WAV a un sous-type inconnu : Filaire lit le PCM et le flottant"),
])
def test_wav_refus(banc, tmp_path, donnees, attendu):
    p = str(tmp_path / "r.wav")
    open(p, "wb").write(donnees)
    assert lance(banc, "lire", p, str(tmp_path / "b.raw"))[:2] == (1, attendu)


def graines_wav(banc, d):
    """Des WAV de toutes les sortes, à abîmer : de fl::snd (16, 24 bits, flottants ; une, deux, six voies) et de FFmpeg
    (8, 24, 32 bits, flottants de 64 bits, six voies, RF64, un bloc LIST)."""
    seeds = []
    for k, (forme, fe, voies, fmt) in enumerate((("sinus", 8000, 1, "16 bits"), ("carré", 44100, 2, "24 bits"), ("bruit blanc", 48000, 6, "32 bits flottants"))):
        src, w = os.path.join(str(d), f"s{k}.raw"), os.path.join(str(d), f"s{k}.wav")
        assert lance(banc, "generer", forme, 440, 0.5, 0.005, fe, voies, src)[0] == 0
        assert lance(banc, "ecrire", src, fmt, w)[0] == 0
        seeds.append(w)
    if FFMPEG:
        for k, options in enumerate((["-c:a", "pcm_u8"], ["-ac", "2", "-c:a", "pcm_s24le"], ["-c:a", "pcm_s32le"], ["-c:a", "pcm_f64le"],
                                     ["-ac", "6", "-c:a", "pcm_s16le"], ["-rf64", "always", "-c:a", "pcm_s16le"], ["-metadata", "title=essai", "-c:a", "pcm_s16le"])):
            w = os.path.join(str(d), f"f{k}.wav")
            subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=22050:duration=0.01", *options, w], check=True,
                           timeout=120)
            seeds.append(w)
    return seeds


def test_wav_abimes_sous_asan(banc, tmp_path):
    """Des WAV de toutes les sortes, abîmés de mille façons (tests/banc_son_fuzz.cpp), lus sous ASan et UBSan : aucun accès
    hors des tampons, aucun comportement indéfini, aucune allocation de plus d'un gigaoctet, aucun fichier qui retienne la
    lecture plus de dix secondes ; chacun se lit (et se réécrit), ou se refuse par une Failure."""
    seeds = graines_wav(banc, tmp_path)
    exe = compile_(tmp_path, "fuzz", [os.path.join(HERE, "banc_son_fuzz.cpp"), CODECS], "-O1", "-g", "-fsanitize=address,undefined",
                   "-fno-sanitize-recover=undefined")
    env = dict(os.environ, ASAN_OPTIONS="detect_stack_use_after_return=0:max_allocation_size_mb=1024")
    for g in (1, 2, 3):
        r = subprocess.run([exe, "20000", str(g), *seeds], capture_output=True, text=True, timeout=1200, env=env)
        assert r.returncode == 0 and r.stderr == "", r.stdout[-2000:] + r.stderr[-4000:]
        lus, refus = (int(x) for x in r.stdout.split()[0:3:2])
        assert lus > 2000 and refus > 2000, r.stdout


# --- créer, mesurer, transformer -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("forme", ["sinus", "carré", "triangle", "dents de scie", "silence"])
def test_generer(banc, tmp_path, forme):
    """Les formes de la famille Signal (fl_signal.h), sur chaque voie, à la fréquence d'échantillonnage demandée."""
    p = str(tmp_path / "g.raw")
    assert lance(banc, "generer", forme, 441, 0.5, 0.25, 44100, 2, p)[0] == 0
    rate, ch, x = raw_read(p)
    assert (rate, ch, len(x)) == (44100, 2, 11025)
    u = (441 * np.arange(11025) / 44100) % 1.0
    attendu = {"sinus": np.sin(2 * np.pi * u), "carré": np.where(u < 0.5, 1.0, -1.0),
               "triangle": np.where(u < 0.25, 4 * u, np.where(u < 0.75, 2 - 4 * u, 4 * u - 4)),
               "dents de scie": 2 * ((u + 0.5) % 1.0) - 1, "silence": np.zeros(11025)}[forme] * (0.0 if forme == "silence" else 0.5)
    assert np.abs(x[:, 0] - attendu).max() < 1e-5 and np.array_equal(x[:, 0], x[:, 1])


def test_bruit_et_niveau(banc, tmp_path):
    p = str(tmp_path / "b.raw")
    assert lance(banc, "generer", "bruit blanc", 0, 0.6, 2, 48000, 1, p)[0] == 0
    _, _, x = raw_read(p)
    assert abs(x.mean()) < 0.01 and abs(x.std() - 0.6 / np.sqrt(3)) < 0.005 and np.abs(x).max() <= 0.6
    code, out, _ = lance(banc, "niveau", p)
    efficace, crete = map(float, out.split())
    assert abs(efficace - np.sqrt(np.mean(x.astype(np.float64) ** 2))) < 1e-6 and crete == pytest.approx(float(np.abs(x).max()), abs=1e-7)
    q = str(tmp_path / "s.raw")
    assert lance(banc, "generer", "sinus", 1000, 1, 1, 48000, 2, q)[0] == 0
    efficace, crete = map(float, lance(banc, "niveau", q)[1].split())
    assert efficace == pytest.approx(1 / np.sqrt(2), abs=1e-6) and crete == pytest.approx(1.0, abs=1e-6)
    raw_write(q, 8000, np.zeros((0, 1)))
    assert lance(banc, "niveau", q)[1] == "0 0"


def test_voies_et_tableaux(banc, tmp_path):
    """Une voie, ou la moyenne des voies (−1), en tableau de flottants de 64 bits ; un tableau en son mono."""
    x = np.stack([np.linspace(-1, 1, 100), np.linspace(1, -1, 100) * 0.5, np.full(100, 0.25)], axis=1)
    p, v = str(tmp_path / "x.raw"), str(tmp_path / "v.f64")
    raw_write(p, 22050, x)
    for voie, attendu in ((0, x[:, 0]), (2, x[:, 2]), (-1, x.astype(np.float32).astype(np.float64).mean(axis=1))):
        assert lance(banc, "voie", p, voie, v)[0] == 0
        assert np.abs(np.fromfile(v, dtype=np.float64) - attendu).max() < 1e-6
    assert lance(banc, "voie", p, 3, v)[:2] == (1, "ECHEC: la voie 3 n'existe pas : ce son a 3 voies, de 0 à 2 (−1 : leur moyenne)")
    np.arange(10, dtype=np.float64).tofile(v)
    assert lance(banc, "tableau", v, 1000, p)[0] == 0
    rate, ch, y = raw_read(p)
    assert (rate, ch) == (1000, 1) and np.array_equal(y[:, 0], np.arange(10, dtype=np.float32))
    assert lance(banc, "tableau", v, 999.5, p)[:2] == (1, "ECHEC: la fréquence d'échantillonnage d'un son est un nombre entier de hertz, de 1 à "
                                                         "1 000 000 (reçu 999.5)")


def test_extraire_bout_volume_stereo(banc, tmp_path):
    x = np.arange(40, dtype=np.float32).reshape(20, 2) / 100
    a, b, o = str(tmp_path / "a.raw"), str(tmp_path / "b.raw"), str(tmp_path / "o.raw")
    raw_write(a, 10, x)
    assert lance(banc, "extraire", a, 0.5, 0.7, o)[0] == 0
    assert np.array_equal(raw_read(o)[2], x[5:12])
    assert lance(banc, "extraire", a, 1.5, -1, o)[0] == 0
    assert np.array_equal(raw_read(o)[2], x[15:])
    assert lance(banc, "extraire", a, 5, 1, o)[0] == 0 and len(raw_read(o)[2]) == 0
    assert lance(banc, "extraire", a, -1, 1, o)[:2] == (1, "ECHEC: le début d'une partie est un nombre de secondes positif ou nul (reçu -1)")
    assert lance(banc, "bout", a, a, o)[0] == 0
    assert np.array_equal(raw_read(o)[2], np.concatenate([x, x]))
    raw_write(b, 20, x)
    assert lance(banc, "bout", a, b, o)[:2] == (1, "ECHEC: deux sons bout à bout ont la même fréquence d'échantillonnage : 10 Hz et 20 Hz "
                                                   "(« Rééchantillonner » accorde l'un à l'autre)")
    raw_write(b, 10, x[:, :1])
    assert lance(banc, "bout", a, b, o)[:2] == (1, "ECHEC: deux sons bout à bout ont le même nombre de voies : 2 et 1 (« Rééchantillonner » "
                                                   "accorde l'un à l'autre)")
    assert lance(banc, "volume", a, -6.0205999, o)[0] == 0
    assert np.abs(raw_read(o)[2] - x / 2).max() < 1e-7
    # La gauche et la droite : la première voie de chacun ; le plus court complété de silence.
    raw_write(b, 10, np.ones((25, 1), np.float32))
    assert lance(banc, "stereo", a, b, o)[0] == 0
    rate, ch, y = raw_read(o)
    assert (rate, ch, len(y)) == (10, 2, 25) and np.array_equal(y[:20, 0], x[:, 0]) and np.all(y[20:, 0] == 0) and np.all(y[:, 1] == 1)


def test_reechantillonner(banc, tmp_path):
    """44,1 → 48 kHz : les sinus exacts, à −90 dB ; 48 → 16 kHz : 6 kHz passe, 12 kHz (au-delà de la nouvelle fréquence de
    Nyquist) disparaît à −100 dB ; les voies : d'une à deux, la même ; de deux à une, la moyenne ; de six à deux, les
    deux premières."""
    a, b = str(tmp_path / "a.raw"), str(tmp_path / "b.raw")
    raw_write(a, 44100, tons(44100, 44100, [1000, 10000, 18000]))
    assert lance(banc, "reechantillonner", a, 48000, 1, b)[0] == 0
    rate, ch, y = raw_read(b)
    assert (rate, ch, len(y)) == (48000, 1, 48000)
    assert np.abs(y[:, 0] - tons(48000, 48000, [1000, 10000, 18000]))[300:-300].max() < 3e-5
    raw_write(a, 48000, 0.4 * np.sin(2 * np.pi * 6000 * np.arange(48000) / 48000) + 0.4 * np.sin(2 * np.pi * 12000 * np.arange(48000) / 48000))
    assert lance(banc, "reechantillonner", a, 16000, 1, b)[0] == 0
    _, _, y = raw_read(b)
    y = y[400:-400, 0].astype(np.float64)
    assert amplitude(y, 16000, 6000) == pytest.approx(0.4, abs=1e-3)
    assert amplitude(y, 16000, 4000) < 0.4 * 1e-5   # le repli de 12 kHz
    # Cinquante sinus au hasard sous 85 % de la fréquence de Nyquist, de phases au hasard : 22,05 → 44,1 kHz, puis 22,05 →
    # 16 kHz, comparés aux sinus exacts.
    rng = np.random.default_rng(5)
    f, ph, amp = rng.uniform(20, 0.85 * 8000, 50), rng.uniform(0, 2 * np.pi, 50), rng.uniform(0, 0.02, 50)
    exacts = lambda fe, n: sum(a_ * np.sin(2 * np.pi * f_ * np.arange(n) / fe + p_) for f_, p_, a_ in zip(f, ph, amp))
    raw_write(a, 22050, exacts(22050, 22050))
    for fe in (44100, 16000):
        assert lance(banc, "reechantillonner", a, fe, 1, b)[0] == 0
        _, _, y = raw_read(b)
        assert len(y) == fe and np.abs(y[:, 0] - exacts(fe, fe))[fe // 20:-fe // 20].max() < 1e-4
    # Les voies
    x = np.stack([np.full(100, 0.2), np.full(100, -0.6), np.full(100, 0.1), np.full(100, 0.3), np.full(100, 0.4), np.full(100, 0.5)], axis=1)
    raw_write(a, 8000, x[:, :1])
    assert lance(banc, "reechantillonner", a, 8000, 2, b)[0] == 0
    assert np.array_equal(raw_read(b)[2], np.repeat(x[:, :1], 2, axis=1).astype(np.float32))
    raw_write(a, 8000, x[:, :2])
    assert lance(banc, "reechantillonner", a, 8000, 1, b)[0] == 0
    assert np.abs(raw_read(b)[2][:, 0] + 0.2).max() < 1e-7
    raw_write(a, 8000, x)
    assert lance(banc, "reechantillonner", a, 8000, 2, b)[0] == 0
    assert np.array_equal(raw_read(b)[2], x[:, :2].astype(np.float32))
    assert lance(banc, "reechantillonner", a, 8000, 33, b)[:2] == (1, "ECHEC: un son a de 1 à 32 voies (reçu 33)")


@pytest.mark.parametrize("args,attendu", [
    (("generer", "triangulaire", 440, 0.5, 1, 44100, 1), "ECHEC: forme inconnue : « triangulaire » (sinus, carré, triangle, dents de scie, bruit blanc ou silence)"),
    (("generer", "sinus", 440, 0.5, -1, 44100, 1), "ECHEC: la durée d'un son est un nombre de secondes positif ou nul (reçu -1)"),
    (("generer", "sinus", 440, "nan", 1, 44100, 1), "ECHEC: l'amplitude doit être un nombre fini (reçu NaN)"),
    (("generer", "sinus", 440, 0.5, 1, 0, 1), "ECHEC: la fréquence d'échantillonnage d'un son est un nombre entier de hertz, de 1 à 1 000 000 (reçu 0)"),
    (("generer", "sinus", 440, 0.5, 1, 44100, 0), "ECHEC: un son a de 1 à 32 voies (reçu 0)"),
    (("generer", "sinus", 440, 0.5, 100000, 48000, 2), "ECHEC: son trop long : 4800000000 échantillons sur 2 voies, quand un son en tient 268 435 456 en "
                                                         "tout (un gigaoctet)"),
])
def test_refus(banc, tmp_path, args, attendu):
    assert lance(banc, *args, str(tmp_path / "x.raw"))[:2] == (1, attendu)


def test_ecrire_refus(banc, tmp_path):
    p = str(tmp_path / "x.raw")
    raw_write(p, 8000, np.zeros(10))
    assert lance(banc, "ecrire", p, "8 bits", str(tmp_path / "x.wav"))[:2] == (1, "ECHEC: format de WAV inconnu : « 8 bits » (« 16 bits », « 24 bits » ou "
                                                                                 "« 32 bits flottants »)")


# --- ALSA sous Linux ---------------------------------------------------------------------------------------------------------

def test_alsa_vrai_null(banc, tmp_path):
    """Le vrai libasound.so.2 de la machine, et son périphérique « null » : il joue, enregistre des zéros, et la liste le
    connaît. Ce que dit la machine sans carte son de « default »."""
    if not any(os.path.exists(os.path.join(d, "libasound.so.2")) for d in ("/usr/lib/x86_64-linux-gnu", "/usr/lib64", "/usr/lib")):
        pytest.skip("libasound.so.2 absent")
    p, r = str(tmp_path / "s.raw"), str(tmp_path / "r.raw")
    assert lance(banc, "generer", "sinus", 440, 0.5, 0.2, 44100, 2, p)[0] == 0
    assert lance(banc, "jouer", p, "null", 1)[:2] == (0, "")
    assert lance(banc, "jouer", p, "null", 0, 50, 1)[0] == 0
    assert lance(banc, "enregistrer", "null", 0.25, 22050, 1, r)[0] == 0
    rate, ch, x = raw_read(r)
    assert (rate, ch, len(x)) == (22050, 1, 5512) and not x.any()
    code, out, err = lance(banc, "peripheriques")
    assert code == 0 and "sortie : null" in out.splitlines() and "entrée : null" in out.splitlines()
    assert err == ""   # les messages d'ALSA sont tus
    code, out, err = lance(banc, "jouer", p, "", 1)
    assert (code == 0 and out == "") or (code, out) == (1, "ECHEC: aucune sortie audio : ALSA n'ouvre pas « default » (aucune carte son ?)")
    assert err == ""


@pytest.fixture(scope="module")
def faux(tmp_path_factory):
    d = tmp_path_factory.mktemp("faux_alsa")
    r = subprocess.run(["g++", "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC", "-o", str(d / "libasound.so.2"),
                        os.path.join(HERE, "faux_alsa.cpp")], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr
    return str(d)


def avec_faux(faux, tmp_path, **scene):
    env = dict(os.environ, LD_LIBRARY_PATH=faux, FAUX_ALSA_JOURNAL=str(tmp_path / "journal.log"), FAUX_ALSA_SORTIE=str(tmp_path / "sortie.raw"))
    for k, v in scene.items():
        env["FAUX_ALSA_" + k.upper()] = str(v)
    if os.path.exists(env["FAUX_ALSA_JOURNAL"]):
        os.remove(env["FAUX_ALSA_JOURNAL"])
    return env


def journal(tmp_path):
    p = tmp_path / "journal.log"
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def discipline(lignes):
    """Tout périphérique ouvert est fermé, les messages d'ALSA tus, aucune faute."""
    assert [l for l in lignes if l.startswith("FAUTE")] == [], lignes
    ouverts = [l for l in lignes if l.startswith("open ")]
    fermes = [l for l in lignes if l.startswith("close ")]
    assert len(ouverts) - sum(1 for l in lignes if l.startswith("open occupe") or l.startswith("open interdit")) >= len(fermes)


def test_alsa_faux_jouer_et_enregistrer(banc, faux, tmp_path):
    """Ce que le faux reçoit est le son, à sa fréquence et ses voies (ALSA convertit le reste) : en flottants, ou en
    entiers de 16 bits quand le périphérique refuse les flottants ; ce qu'il donne, un sinus par voie, revient tel quel."""
    p = str(tmp_path / "s.raw")
    assert lance(banc, "generer", "sinus", 1000, 0.5, 0.3, 44100, 2, p)[0] == 0
    _, _, x = raw_read(p)
    env = avec_faux(faux, tmp_path)
    assert lance(banc, "jouer", p, "", 1, env=env)[:2] == (0, "")
    rate, ch, y = raw_read(str(tmp_path / "sortie.raw"))
    assert (rate, ch) == (44100, 2) and np.array_equal(x, y)
    lignes = journal(tmp_path)
    assert lignes[:3] == ["error_handler 1", "open default 0 0", "set_params 14 3 2 44100 1 100000"], lignes[:4]
    assert lignes[-2:] == ["drain default", "close default"]
    discipline(lignes)
    env = avec_faux(faux, tmp_path, sans_flottant=1)
    assert lance(banc, "jouer", p, "casque", 1, env=env)[0] == 0
    _, _, y = raw_read(str(tmp_path / "sortie.raw"))
    assert np.abs(x - y).max() <= 0.5 / 32768 + 1e-9
    assert "set_params 2 3 2 44100 1 100000" in journal(tmp_path)
    for scene in ({}, {"sans_flottant": 1}):
        env = avec_faux(faux, tmp_path, **scene)
        r = str(tmp_path / "r.raw")
        assert lance(banc, "enregistrer", "micro", 0.5, 48000, 2, r, env=env)[0] == 0
        rate, ch, y = raw_read(r)
        assert (rate, ch, len(y)) == (48000, 2, 24000)
        assert amplitude(y[:, 0], 48000, 1000) == pytest.approx(0.25, abs=1e-3) and amplitude(y[:, 1], 48000, 500) == pytest.approx(0.125, abs=1e-3)
        assert "open micro_usb 1 0" in journal(tmp_path)
        discipline(journal(tmp_path))


def test_alsa_faux_choix(banc, faux, tmp_path):
    """La liste ; un périphérique par son numéro, son nom, une partie de son nom, ou un nom ALSA que la liste ne donne pas."""
    env = avec_faux(faux, tmp_path)
    code, out, _ = lance(banc, "peripheriques", env=env)
    assert out.splitlines() == ["entrée : default", "entrée : hw:CARD=Faux,DEV=0", "entrée : micro_usb", "sortie : default", "sortie : hw:CARD=Faux,DEV=0",
                                "sortie : casque"]
    assert "free_hint" in journal(tmp_path)
    p = str(tmp_path / "s.raw")
    assert lance(banc, "generer", "silence", 0, 0, 0.01, 8000, 1, p)[0] == 0
    for qui, nom in (("2", "casque"), ("1", "hw:CARD=Faux,DEV=0"), ("CASQUE", "casque"), ("hw:CARD=Faux,DEV=0", "hw:CARD=Faux,DEV=0"),
                     ("plughw:CARD=Faux", "plughw:CARD=Faux")):
        env = avec_faux(faux, tmp_path)
        lance(banc, "jouer", p, qui, 1, env=env)
        assert f"open {nom} 0 0" in journal(tmp_path), (qui, journal(tmp_path))


@pytest.mark.parametrize("qui,scene,attendu", [
    ("occupe", {}, "ECHEC: la sortie « occupe » est prise par un autre programme"),
    ("interdit", {}, "ECHEC: accès refusé à la sortie « interdit » : l'utilisateur doit être du groupe « audio » (sudo usermod -aG audio $USER, puis une "
                     "nouvelle session)"),
    ("enceinte", {}, "ECHEC: la sortie « enceinte » n'existe pas ; ALSA connaît : « default », « hw:CARD=Faux,DEV=0 », « casque »"),
    ("7", {}, "ECHEC: il n'y a pas de sortie numéro 7 : les numéros vont de 0 à 2"),
    ("", {"sans_carte": 1}, "ECHEC: aucune sortie audio : ALSA n'ouvre pas « default » (aucune carte son ?)"),
    ("", {"debranche": 3}, "ECHEC: la sortie « default » ne répond plus : débranchée ?"),
])
def test_alsa_faux_refus(banc, faux, tmp_path, qui, scene, attendu):
    p = str(tmp_path / "s.raw")
    assert lance(banc, "generer", "sinus", 440, 0.5, 0.5, 44100, 1, p)[0] == 0
    env = avec_faux(faux, tmp_path, **scene)
    assert lance(banc, "jouer", p, qui, 1, env=env)[:2] == (1, attendu)
    discipline(journal(tmp_path))


def test_alsa_faux_debordement(banc, faux, tmp_path):
    """Un débordement (EPIPE) au deuxième transfert : snd_pcm_recover, et tout le son passe quand même."""
    p = str(tmp_path / "s.raw")
    assert lance(banc, "generer", "sinus", 440, 0.5, 0.3, 44100, 1, p)[0] == 0
    env = avec_faux(faux, tmp_path, panne=2)
    assert lance(banc, "jouer", p, "", 1, env=env)[:2] == (0, "")
    assert "recover -32 1" in journal(tmp_path)
    assert len(raw_read(str(tmp_path / "sortie.raw"))[2]) == 13230
    env = avec_faux(faux, tmp_path, panne=3)
    assert lance(banc, "enregistrer", "", 0.2, 44100, 1, str(tmp_path / "r.raw"), env=env)[0] == 0
    assert "recover -32 1" in journal(tmp_path) and len(raw_read(str(tmp_path / "r.raw"))[2]) == 8820


def test_alsa_faux_sans_attendre(banc, faux, tmp_path):
    """Un son de trois secondes joué sans attendre, au rythme du faux : il joue encore ; arrêté, ALSA jette le reste (drop)."""
    p = str(tmp_path / "s.raw")
    assert lance(banc, "generer", "sinus", 440, 0.5, 3, 44100, 2, p)[0] == 0
    env = avec_faux(faux, tmp_path, temps=1)
    assert lance(banc, "jouer", p, "", 0, 200, 1, env=env)[:2] == (0, "jouait")
    lignes = journal(tmp_path)
    assert "drop default" in lignes and "drain default" not in lignes and lignes[-1] == "close default"
    assert len(raw_read(str(tmp_path / "sortie.raw"))[2]) < 44100 * 3 // 2
    discipline(lignes)
    # Sans l'arrêter : la fin du programme l'arrête de même.
    env = avec_faux(faux, tmp_path, temps=1)
    assert lance(banc, "jouer", p, "", 0, 100, 0, env=env)[:2] == (0, "jouait")
    assert "drop default" in journal(tmp_path) and journal(tmp_path)[-1] == "close default"


def test_alsa_sous_asan(faux, tmp_path):
    """Le banc et le faux sous ASan et UBSan : aucune fuite (les noms des indications libérés par free), aucun accès hors
    des tampons."""
    exe = compile_(tmp_path, "banc_san", [os.path.join(HERE, "banc_son.cpp"), CODECS, TRANSPORT], "-O1", "-g", "-fsanitize=address,undefined",
                   "-fno-sanitize-recover=undefined")
    p = str(tmp_path / "s.raw")
    assert lance(exe, "generer", "sinus", 440, 0.5, 0.5, 44100, 2, p)[0] == 0
    env = avec_faux(faux, tmp_path, temps=1)
    for args in (("peripheriques",), ("jouer", p, "casque", 1), ("jouer", p, "", 0, 100, 1), ("enregistrer", "micro", 0.2, 48000, 2, str(tmp_path / "r.raw"))):
        code, out, err = lance(exe, *args, env=env)
        assert code == 0 and err == "", (args, out, err[-3000:])


@pytest.mark.parametrize("avant,apres,attendu", [
    # Sans gestionnaire, ALSA écrit ses messages sur la sortie d'erreur.
    ("        if (r->setErrorHandler) r->setErrorHandler(quiet);\n", "", "FAUTE snd_lib_error_set_handler jamais appelé"),
    # Sans fermer le périphérique.
    ("        if (h_) alsa().close(h_);\n    }\n    void* handle()", "    }\n    void* handle()", "jamais fermé"),
    # Sans rendre les indications.
    ("    a.freeHint(hints);\n", "", "indications jamais rendues"),
    # Sans snd_pcm_recover : le débordement dure.
    ("        const int r = alsa().recover(h_, static_cast<int>(err), 1);", "        const int r = 0;", "bloquée ?"),
    # Sans drop à l'arrêt : le reste du son serait joué.
    ("            a.drop(pcm.handle());\n            return true;", "            return true;", "drop"),
])
def test_alsa_le_faux_voit_ce_qu_on_lui_retire(faux, tmp_path, avant, apres, attendu):
    """Le faux ALSA n'est pas complaisant : sans ce qui compte, le journal le dit."""
    source = open(TRANSPORT, encoding="utf-8").read()
    assert source.count(avant) == 1, avant
    (tmp_path / "sound_transport.cpp").write_text(source.replace(avant, apres), encoding="utf-8")
    exe = compile_(tmp_path, "mutant", [os.path.join(HERE, "banc_son.cpp"), CODECS, str(tmp_path / "sound_transport.cpp")], "-O1")
    p = str(tmp_path / "s.raw")
    assert lance(exe, "generer", "sinus", 440, 0.5, 3, 44100, 2, p)[0] == 0
    env = avec_faux(faux, tmp_path, temps=1, panne=2)
    sorties = [lance(exe, *args, env=env) for args in (("peripheriques",), ("jouer", p, "", 0, 200, 1))]
    lignes = "\n".join(journal(tmp_path))
    texte = lignes + "\n".join(o + e for _, o, e in sorties)
    if attendu == "drop":
        assert "drop default" not in lignes, lignes[-500:]
    else:
        assert attendu in texte, texte[-3000:]


# --- WASAPI sous Windows, contre un faux ------------------------------------------------------------------------------------

def banc_wasapi(d, *flags, source=None, name="banc_wasapi"):
    """Le banc Windows : sound_transport.cpp (ou sa copie altérée, incluse par le banc) compilé pour Windows, contre les
    en-têtes factices ; les traitements, pour Linux."""
    inclus = ["-I", os.path.dirname(source)] if source else []
    return compile_(d, name, [os.path.join(HERE, "banc_son_windows.cpp"), CODECS], *inclus, "-O1", "-g", "-I", WINSTUB, *flags)


@pytest.fixture(scope="module")
def win(tmp_path_factory):
    return banc_wasapi(tmp_path_factory.mktemp("banc_wasapi"), "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror")


@pytest.mark.parametrize("partie", ["liste", "jouer", "enregistrer", "fond", "fonddebranche", "silences", "sansole"])
def test_wasapi_parties(win, partie):
    """liste : les sorties et les entrées, leurs noms en UTF-8. jouer : un sinus de 1000 Hz sur trois sorties (flottants 48
    kHz stéréo, 16 bits 44,1 kHz mono, 24 bits dans 32 à 96 kHz sur six voies), désignées vide, par une partie du nom, un
    numéro ou le nom entier : reçu à leur format, à la bonne amplitude sur chaque voie. enregistrer : à 44,1, 22,05, 16 et
    48 kHz, en mono et en stéréo, depuis deux entrées. fond : trente secondes jouées sans attendre, arrêtées ; un son en
    remplace un autre. fonddebranche : la sortie débranchée en route, dite au son suivant. silences : des paquets
    silencieux, des zéros. sansole : COM absent, et le dire. Chaque partie finit par la discipline : tout objet COM rendu,
    toute mémoire de CoTaskMemAlloc libérée, COM refermé sur chaque fil, rien d'appelé hors de COM, tout tampon rendu,
    tout client arrêté."""
    code, out, err = lance(win, partie)
    assert code == 0 and err == "", out + err


@pytest.mark.parametrize("cas", ["aucun", "aucunmicro", "acces", "exclusif", "debranche", "bloquee", "muette", "format", "nom", "numero", "frequence"])
def test_wasapi_refus(win, cas):
    code, out, err = lance(win, "refus", cas)
    assert code == 0 and err == "", out + err


def test_wasapi_sous_asan(tmp_path):
    exe = banc_wasapi(tmp_path, "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined", name="banc_wasapi_san")
    for partie in ("tout", "sansole"):
        code, out, err = lance(exe, partie)
        assert code == 0 and err == "", out + err[-3000:]


@pytest.mark.parametrize("avant,apres,attendu", [
    # Le format du mélange jamais libéré.
    ("    h = s.client->Initialize(kShared, 0, kBufferTime, 0, format, nullptr);\n    api().coFree(format);",
     "    h = s.client->Initialize(kShared, 0, kBufferTime, 0, format, nullptr);", "jamais libéré (le format du mélange)"),
    # Le nom d'un périphérique jamais libéré.
    ("    api().clearVariant(&v);\n    return name;", "    return name;", "jamais libéré (le nom d'un périphérique)"),
    # Une sortie jamais arrêtée.
    ("    s.client->Stop();\n    if (stopped) s.client->Reset();", "    if (stopped) s.client->Reset();", "sans avoir été arrêté"),
    # COM jamais refermé.
    ("        if (open_) api_.coUninit();\n", "", "COM jamais refermé"),
    # Un paquet d'entrée jamais rendu.
    ("            in->ReleaseBuffer(got);\n", "", "pas rendu"),
    # Les paquets silencieux lus comme les autres.
    ("            if ((flags & kSilent) || !data)", "            if (!data)", "silences"),
    # Une sortie arrêtée sans être vidée.
    ("    if (stopped) s.client->Reset();\n", "", "arrêtée et vidée"),
    # Un pointeur COM jamais rendu.
    ("        if (p_) p_->Release();\n        p_ = nullptr;", "        p_ = nullptr;", "objets COM rendus"),
])
def test_wasapi_le_faux_voit_ce_qu_on_lui_retire(tmp_path, avant, apres, attendu):
    """Le faux WASAPI n'est pas complaisant : sans ce qui compte, le banc échoue."""
    source = open(TRANSPORT, encoding="utf-8").read()
    assert source.count(avant) == 1, avant
    (tmp_path / "sound_transport.cpp").write_text(source.replace(avant, apres), encoding="utf-8")
    (tmp_path / "sound_transport.h").write_text(open(os.path.join(RESOURCES, "sound_transport.h"), encoding="utf-8").read(), encoding="utf-8")
    exe = banc_wasapi(tmp_path, source=str(tmp_path / "sound_transport.cpp"), name="mutant")
    r = subprocess.run([exe, "tout"], capture_output=True, timeout=300)
    out = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    assert r.returncode != 0 and attendu in out, out[-3000:]


# --- la compilation --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("compiler", ["g++", "clang++"])
def test_compilation_sans_avertissement(compiler, tmp_path):
    """Le transport et les traitements se compilent sans le moindre avertissement, sous Linux et (contre les en-têtes
    factices) sous Windows ; et après les macros de <windows.h> (min, max, near, far…)."""
    if not shutil.which(compiler):
        pytest.skip(compiler + " absent")
    for source in (TRANSPORT, CODECS):
        r = subprocess.run([compiler, "-std=c++17", "-O2", *WARNINGS, "-I", RESOURCES, "-c", "-o", os.devnull, source], capture_output=True, text=True,
                           timeout=600)
        assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
    r = subprocess.run([compiler, "-std=c++17", "-fsyntax-only", *WARNINGS, "-D_WIN32=1", "-I", RESOURCES, "-I", WINSTUB, TRANSPORT], capture_output=True,
                       text=True, timeout=600)
    assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
    avant = tmp_path / "avant.h"
    avant.write_text("".join(f"#include <{h}>\n" for h in ("algorithm", "array", "cmath", "cstdlib", "cstring", "string", "utility", "vector", "cstddef",
                                                             "cstdint", "stdexcept", "memory", "atomic", "chrono", "new", "cerrno", "thread", "mutex",
                                                             "condition_variable", "future", "functional", "random", "limits", "exception")))
    for source in (TRANSPORT, CODECS):
        r = subprocess.run([compiler, "-std=c++17", "-fsyntax-only", "-I", RESOURCES, "-include", str(avant), "-include",
                            os.path.join(WINSTUB, "macros_hostiles.h"), source], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr[:4000]
