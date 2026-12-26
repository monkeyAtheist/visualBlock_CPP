"""La caméra et les fichiers vidéo des programmes générés (0.51), au plus près : fl::vid, sans Filaire autour.

  - l'AVI en MJPEG écrit par fl::vid (tests/banc_video.cpp), relu par FFmpeg, par OpenCV et par fl::vid : ses images
    sont celles que PIL décode des mêmes octets ; sa cadence, NTSC comprise ; l'OpenDML au-delà d'un segment RIFF, lu
    en entier par les trois ; l'accès direct ; une écriture arrêtée en route, lisible jusqu'à ses dernières images ;
  - l'AVI écrit par FFmpeg : MJPEG 4:2:0 et 4:4:4, RVB 24 et 32 bits relus ; un autre codec refusé, et nommé ;
  - les refus : cadence, qualité, tailles différentes, fichier absent, dossier absent, fichier qui n'est pas un AVI ;
  - les fichiers abîmés : une hauteur de −2³¹, une image dont l'en-tête JPEG annonce 64861 × 2472 pixels sur quelques
    centaines d'octets, une cadence que ni « strh » ni « avih » ne disent ; des AVI de toutes les sortes abîmés au hasard
    (tests/banc_video_fuzz.cpp), lus sous ASan et UBSan sans rien lire ni écrire hors de leurs tampons, ni s'attarder ;
  - la caméra sous Linux, contre de fausses caméras V4L2 (tests/banc_video_v4l2.cpp) : la liste des nœuds (métadonnées,
    pilote ancien, nœud interdit écartés), le choix d'une caméra ; le mode le plus proche de la demande (tailles
    discrètes ou pas à pas, cadences discrètes, continues ou tues) ; les neuf formats, convertis comme OpenCV les
    convertit, lignes complétées comprises, et le MJPEG sans tables de Huffman ; la dernière image et les sautées ; la
    panne ; les images fautives sautées ; les refus du pilote ; la discipline (tout descripteur et tout tampon rendus,
    REQBUFS(0) après STREAMOFF et munmap) ; sous ASan et UBSan ; le faux voit ce qu'on retire ;
  - la caméra et la lecture sous Windows, contre un faux Media Foundation (tests/banc_video_windows.cpp) : la liste, le
    choix du type natif et la conversion en RGB32, les images (tampon 2D ou contigu, de haut en bas ou de bas en haut),
    la dernière image, une caméra qui se tait et qu'on ferme quand même, débranchée, préemptée, qui change de taille ;
    les vidéos que Windows lit (MP4, AVI d'un autre codec) et leurs sauts ; une édition N sans Media Foundation ; la
    discipline de COM (références, mémoire, ouvertures, fils) ; sous ASan ; le faux voit ce qu'on retire ;
  - la compilation sans avertissement par g++ et clang++, et la branche Windows (contre les en-têtes factices) après les
    macros de <windows.h>.

    python3 -m pytest tests/test_video_transport.py
"""
import json
import os
import shutil
import struct
import subprocess
import time

import pytest

from harness import ROOT

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")
from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(HERE, "winstub")
CODECS = os.path.join(RESOURCES, "image_codecs.cpp")
AVI = os.path.join(RESOURCES, "video_avi.cpp")
TRANSPORT = os.path.join(RESOURCES, "video_transport.cpp")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]
WRAP = "-Wl,--wrap=open,--wrap=close,--wrap=ioctl,--wrap=mmap,--wrap=munmap,--wrap=poll"
FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def compile_(d, name, sources, *flags, compiler="g++"):
    exe = os.path.join(str(d), name)
    r = subprocess.run([compiler, "-std=c++17", *flags, "-I", RESOURCES, "-o", exe, *sources, "-pthread"], capture_output=True, text=True,
                       timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def outil(tmp_path_factory):
    d = tmp_path_factory.mktemp("banc_video")
    sources = [os.path.join(HERE, "banc_video.cpp"), AVI, TRANSPORT, CODECS]
    # Le second écrit un segment RIFF tous les 200 000 octets au lieu d'un gigaoctet : l'OpenDML sans écrire un gigaoctet.
    return (compile_(d, "banc_video", sources, "-O1", *WARNINGS),
            compile_(d, "banc_video_seg", sources, "-O1", "-DFL_AVI_SEGMENT_LIMIT=200000"))


def lance(exe, *args):
    r = subprocess.run([exe, *map(str, args)], capture_output=True, timeout=600)
    return r.returncode, r.stdout.decode("utf-8").strip(), r.stderr.decode("utf-8")


def raw_read(path):
    d = open(path, "rb").read()
    w, h = struct.unpack("<ii", d[:8])
    return np.frombuffer(d[8:], dtype=np.uint8).reshape(h, w, 4).copy()


def raw_write(path, a):
    a = np.ascontiguousarray(a, dtype=np.uint8)
    with open(path, "wb") as f:
        f.write(struct.pack("<ii", a.shape[1], a.shape[0]))
        f.write(a.tobytes())


def motif(w, h, k):
    """La mire de l'image k, comme banc_video.cpp la dessine."""
    s = max(w // 5, 1)
    sx, sy = (k * 7) % max(w - s, 1), (k * 3) % max(h - s, 1)
    x = np.arange(w)[None, :].repeat(h, 0)
    y = np.arange(h)[:, None].repeat(w, 1)
    img = np.zeros((h, w, 3), np.int32)
    img[..., 0] = x * 255 // max(w - 1, 1)
    img[..., 1] = y * 255 // max(h - 1, 1)
    img[..., 2] = (k * 37) % 256
    img[(x >= sx) & (x < sx + s) & (y >= sy) & (y < sy + s)] = 255
    return img


def blocs_00dc(data):
    """Les images d'un AVI, dans l'ordre du fichier : les blocs « 00dc » de tous ses segments."""
    out = []

    def walk(at, end):
        while at + 8 <= end:
            cid, n = data[at:at + 4], struct.unpack("<I", data[at + 4:at + 8])[0]
            if cid in (b"RIFF", b"LIST"):
                walk(at + 12, min(end, at + 8 + n) if n else end)
            elif cid == b"00dc":
                out.append(data[at + 8:at + 8 + n])
            at += 8 + n + (n & 1)
    walk(0, len(data))
    return out


def sondage(path):
    r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                        "stream=codec_name,width,height,r_frame_rate,nb_read_frames", "-of", "json", path], capture_output=True, text=True,
                       timeout=300)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["streams"][0]


def images_ffmpeg(path, w, h):
    r = subprocess.run([FFMPEG, "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, timeout=300)
    assert r.returncode == 0, r.stderr
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, h, w, 3)


def images_opencv(path):
    c = cv2.VideoCapture(path)
    n = 0
    while c.read()[0]:
        n += 1
    return n, c.get(cv2.CAP_PROP_FPS)


def toutes(exe, path, d):
    """Les images que fl::vid lit, l'une après l'autre."""
    os.makedirs(d, exist_ok=True)
    code, out, err = lance(exe, "tout", path, d)
    assert code == 0, out + err
    return [raw_read(os.path.join(d, f"{k}.raw")) for k in range(int(out))]


avec_ffmpeg = pytest.mark.skipif(not FFMPEG or not FFPROBE, reason="FFmpeg absent")


# --- l'AVI écrit par fl::vid ---------------------------------------------------------------------------------------------

@avec_ffmpeg
def test_ecrit_relu_par_ffmpeg_opencv_et_filaire(outil, tmp_path):
    """30 images de 160 × 120 à 25 i/s : FFmpeg y voit du MJPEG de cette taille, à cette cadence, et toutes les images ;
    OpenCV aussi. Chaque image que fl::vid relit est celle que PIL décode des mêmes octets (3 niveaux près), et la mire
    d'origine de près."""
    banc, _ = outil
    p = str(tmp_path / "a.avi")
    assert lance(banc, "ecrire", p, 25, 90, 30, 160, 120)[:2] == (0, "30")
    s = sondage(p)
    assert (s["codec_name"], s["width"], s["height"], s["r_frame_rate"], s["nb_read_frames"]) == ("mjpeg", 160, 120, "25/1", "30")
    assert images_opencv(p) == (30, 25.0)
    assert lance(banc, "info", p)[1] == "160 120 25.000000 30 1.200000 MJPG"
    nous = toutes(banc, p, str(tmp_path / "a"))
    blocs = blocs_00dc(open(p, "rb").read())
    assert len(nous) == len(blocs) == 30
    for k, (img, bloc) in enumerate(zip(nous, blocs)):
        pil = np.asarray(Image.open(__import__("io").BytesIO(bloc)).convert("RGB")).astype(int)
        assert np.abs(img[..., :3].astype(int) - pil).max() <= 3, k
        assert np.abs(img[..., :3].astype(int) - motif(160, 120, k)).mean() < 3, k
        assert (img[..., 3] == 255).all()


@avec_ffmpeg
@pytest.mark.parametrize("cadence,attendu", [(29.97, "30000/1001"), (59.94, "60000/1001"), (12.5, "25/2"), (0.5, "1/2"), (30, "30/1")])
def test_cadences(outil, tmp_path, cadence, attendu):
    """La cadence s'écrit en fraction exacte : 29,97 est 30000/1001, comme le veut la télévision."""
    banc, _ = outil
    p = str(tmp_path / "c.avi")
    assert lance(banc, "ecrire", p, cadence, 80, 3, 32, 24)[0] == 0
    assert sondage(p)["r_frame_rate"] == attendu
    assert abs(float(lance(banc, "info", p)[1].split()[2]) - cadence) < 1e-4


@avec_ffmpeg
def test_opendml_plusieurs_segments(outil, tmp_path):
    """Au-delà de la limite d'un segment RIFF, la vidéo continue en segments « AVIX » indexés (OpenDML) : FFmpeg, OpenCV
    et fl::vid lisent les 120 images, les mêmes que celles d'une vidéo d'un seul segment ; l'accès direct va où on le
    lui dit, au-delà de la fin compris."""
    banc, seg = outil
    p, q = str(tmp_path / "seg.avi"), str(tmp_path / "un.avi")
    assert lance(seg, "ecrire", p, 30, 80, 120, 320, 240)[:2] == (0, "120")
    assert lance(banc, "ecrire", q, 30, 80, 120, 320, 240)[:2] == (0, "120")
    data = open(p, "rb").read()
    assert data.count(b"AVIX") >= 2 and data.count(b"ix00") >= 3 and b"AVIX" not in open(q, "rb").read()
    assert sondage(p)["nb_read_frames"] == "120"
    assert images_opencv(p)[0] == 120
    assert np.array_equal(images_ffmpeg(p, 320, 240), images_ffmpeg(q, 320, 240))
    a, b = toutes(banc, p, str(tmp_path / "p")), toutes(banc, q, str(tmp_path / "q"))
    assert len(a) == len(b) == 120 and all(np.array_equal(x, y) for x, y in zip(a, b))
    assert lance(banc, "suite", p, 119, 0, -1, 57, -1, 120, 5000)[1] == "119 0 1 57 58 -1 -1"


@avec_ffmpeg
def test_ecriture_arretee_en_route(outil, tmp_path):
    """Un programme arrêté sans fermer sa vidéo : l'en-tête dit la piste dès la première image ; ses tailles et ses index
    manquent, et les lecteurs parcourent les données. FFmpeg, OpenCV et fl::vid lisent toutes les images écrites, dans
    un seul segment comme dans plusieurs."""
    banc, seg = outil
    for exe, n, w, h, segments in ((banc, 20, 160, 120, 0), (seg, 150, 320, 240, 3)):
        p = str(tmp_path / f"abandon{n}.avi")
        assert lance(exe, "abandon", p, 25, 80, n, w, h)[0] == 0
        data = open(p, "rb").read()
        assert data.count(b"AVIX") == segments
        dernier = data.rfind(b"RIFF")   # le segment en cours : sa taille, nulle, n'a pas été écrite
        assert data[dernier + 4:dernier + 8] == b"\0\0\0\0"
        assert lance(banc, "info", p)[1] == f"{w} {h} 25.000000 {n} {n / 25:.6f} MJPG"
        assert sondage(p)["nb_read_frames"] == str(n)
        assert images_opencv(p)[0] == n
        assert len(toutes(banc, p, str(tmp_path / f"ab{n}"))) == n


# --- l'AVI écrit par FFmpeg -----------------------------------------------------------------------------------------------

@avec_ffmpeg
@pytest.mark.parametrize("nom,options,tolerance", [
    ("mjpeg420", ["-c:v", "mjpeg", "-pix_fmt", "yuvj420p", "-q:v", "3"], None),
    ("mjpeg444", ["-c:v", "mjpeg", "-pix_fmt", "yuvj444p", "-q:v", "3"], 4),
    ("bgr24", ["-c:v", "rawvideo", "-pix_fmt", "bgr24"], 0),
    ("bgra", ["-c:v", "rawvideo", "-pix_fmt", "bgra"], 0),
])
def test_avi_de_ffmpeg(outil, tmp_path, nom, options, tolerance):
    """Un AVI que FFmpeg écrit : MJPEG (4:2:0, comparé à ce que PIL décode des mêmes octets, FFmpeg convertissant le 4:2:0
    à sa façon ; 4:4:4, comparé à FFmpeg), RVB 24 et 32 bits (à l'identique)."""
    banc, _ = outil
    p = str(tmp_path / f"{nom}.avi")
    r = subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=176x144:rate=24", "-frames:v", "36", *options, p],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    code, info, _ = lance(banc, "info", p)
    assert code == 0 and info.startswith("176 144 24.000000 36 1.500000 "), info
    nous = toutes(banc, p, str(tmp_path / nom))
    assert len(nous) == 36
    if tolerance is None:
        for img, bloc in zip(nous, blocs_00dc(open(p, "rb").read())):
            pil = np.asarray(Image.open(__import__("io").BytesIO(bloc)).convert("RGB")).astype(int)
            assert np.abs(img[..., :3].astype(int) - pil).max() <= 3
    else:
        ff = images_ffmpeg(p, 176, 144)
        assert max(int(np.abs(img[..., :3].astype(int) - f.astype(int)).max()) for img, f in zip(nous, ff)) <= tolerance


@avec_ffmpeg
def test_codec_que_filaire_ne_lit_pas(outil, tmp_path):
    """Un AVI en MPEG-4 : pas pour fl::vid, qui nomme le codec (« FMP4 ») pour le dire ; ailleurs que sous Windows,
    openVideo le refuse en le nommant."""
    banc, _ = outil
    p = str(tmp_path / "mpeg4.avi")
    r = subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=176x144:rate=24", "-frames:v", "12", "-c:v", "mpeg4", p],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    assert lance(banc, "info", p)[:2] == (1, "NON-AVI FMP4")


def test_refus(outil, tmp_path):
    """Ce que l'écriture et la lecture refusent, et comment elles le disent."""
    banc, _ = outil
    p = str(tmp_path / "r.avi")
    assert lance(banc, "ecrire", p, 0, 80, 1, 8, 8)[:2] == (1, "ECHEC: la cadence d'une vidéo va de 0,01 à 1000 images par seconde")
    assert lance(banc, "ecrire", p, 1001, 80, 1, 8, 8)[:2] == (1, "ECHEC: la cadence d'une vidéo va de 0,01 à 1000 images par seconde")
    assert lance(banc, "ecrire", p, 25, 0, 1, 8, 8)[:2] == (1, "ECHEC: la qualité d'une vidéo va de 1 à 100")
    absent = str(tmp_path / "nulle" / "part.avi")
    code, out, _ = lance(banc, "ecrire", absent, 25, 80, 1, 8, 8)
    assert code == 1 and out == f"ECHEC-FICHIER: impossible de créer la vidéo « {absent} » : No such file or directory", out
    a, b = str(tmp_path / "a.raw"), str(tmp_path / "b.raw")
    raw_write(a, np.full((10, 12, 4), 200, np.uint8))
    raw_write(b, np.full((12, 10, 4), 200, np.uint8))
    assert lance(banc, "ajouter", p, 25, 80, a, a, b)[:2] == (1, "ECHEC: les images d'une vidéo ont toutes la même taille : 12 × 10 comme la "
                                                                    "première, et non 10 × 12 (« Redimensionner » de la famille Image)")
    # La vidéo ainsi interrompue garde ses deux premières images.
    assert lance(banc, "info", p)[1] == "12 10 25.000000 2 0.080000 MJPG"
    manque = str(tmp_path / "manque.avi")
    code, out, _ = lance(banc, "info", manque)
    assert code == 1 and out == f"ECHEC-FICHIER: impossible d'ouvrir la vidéo « {manque} » : No such file or directory", out
    png = str(tmp_path / "image.png")
    Image.new("RGB", (4, 4)).save(png)
    assert lance(banc, "info", png)[:2] == (1, "NON-AVI")
    # Un AVI coupé dans son en-tête : abîmé.
    ok = str(tmp_path / "ok.avi")
    assert lance(banc, "ecrire", ok, 25, 80, 3, 16, 16)[0] == 0
    coupe = str(tmp_path / "coupe.avi")
    open(coupe, "wb").write(open(ok, "rb").read()[:150])
    assert lance(banc, "info", coupe)[:2] == (1, f"ECHEC: la vidéo « {coupe} » est abîmée : aucune piste vidéo")
    # Une image hors de la vidéo : la fin, sans erreur.
    assert lance(banc, "lire", ok, 3, str(tmp_path / "x.raw"))[:2] == (0, "FIN")


def test_en_tetes_abimes(outil, tmp_path):
    """Ce que le premier passage au hasard (0.51) a trouvé : une hauteur de −2³¹ dans l'en-tête, qui n'a pas d'opposé en
    32 bits ; une image de quelques centaines d'octets dont l'en-tête JPEG annonce 64861 × 2472 pixels, qui se décodait
    en huit secondes, en zéros ; une vidéo qui ne dit sa cadence nulle part, qui en disait 0 image par seconde."""
    banc, _ = outil
    ok = str(tmp_path / "ok.avi")
    assert lance(banc, "ecrire", ok, 25, 80, 3, 32, 24)[0] == 0
    d = open(ok, "rb").read()

    def variante(nom, *changes):
        v = bytearray(d)
        for at, octets in changes:
            v[at:at + len(octets)] = octets
        p = str(tmp_path / nom)
        open(p, "wb").write(bytes(v))
        return p

    # « strf » : le BITMAPINFOHEADER, sa largeur puis sa hauteur après sa propre taille.
    strf = d.find(b"strf")
    p = variante("haut.avi", (strf + 16, struct.pack("<i", -2 ** 31)))
    assert lance(banc, "info", p)[:2] == (1, f"ECHEC: la vidéo « {p} » est abîmée : taille d'image impossible (32 × -2147483648)")
    # La deuxième image : son SOF0 annonce 2472 lignes de 64861 pixels. Refusée d'emblée ; les autres se lisent.
    premiere = d.find(b"00dc", d.find(b"movi"))
    sof = d.find(b"\xff\xc0\x00\x11\x08", d.find(b"00dc", premiere + 8))
    p = variante("grand.avi", (sof + 5, struct.pack(">HH", 2472, 64861)))
    debut = time.monotonic()
    code, out, _ = lance(banc, "lire", p, 1, str(tmp_path / "x.raw"))
    assert (code, out) == (1, f"ECHEC: la vidéo « {p} » est abîmée : une image JPEG illisible (le JPEG est abîmé : trop peu de "
                              "données pour une image de 64861 × 2472)"), out
    assert time.monotonic() - debut < 5
    assert lance(banc, "lire", p, 0, str(tmp_path / "x.raw"))[:2] == (0, "0")
    assert lance(banc, "lire", p, 2, str(tmp_path / "x.raw"))[:2] == (0, "2")
    # Ni « strh » (rate et scale) ni « avih » (microsecondes par image) : 25 i/s, comme FFmpeg.
    strh, avih = d.find(b"strh"), d.find(b"avih")
    p = variante("cadence.avi", (strh + 8 + 20, bytes(8)), (avih + 8, bytes(4)))
    assert lance(banc, "info", p)[1] == "32 24 25.000000 3 0.120000 MJPG"


def test_avi_abimes_sous_asan(outil, tmp_path):
    """Des AVI de toutes les sortes (un segment, trois segments OpenDML, une écriture arrêtée en route, une cadence NTSC ;
    ceux de FFmpeg en MJPEG 4:2:0 et 4:4:4, en RVB 24 et 32 bits, et en MPEG-4), abîmés de mille façons
    (tests/banc_video_fuzz.cpp), ouverts et lus sous ASan et UBSan : aucun accès hors des tampons, aucun comportement
    indéfini, aucune allocation de plus d'un gigaoctet, aucun fichier qui retienne la lecture plus de dix secondes ; chacun
    se lit, ou se refuse par une Failure."""
    banc, _ = outil
    petit = compile_(tmp_path, "banc_video_6000", [os.path.join(HERE, "banc_video.cpp"), AVI, TRANSPORT, CODECS], "-O1",
                     "-DFL_AVI_SEGMENT_LIMIT=6000")
    graines = []

    def graine(nom):
        graines.append(str(tmp_path / nom))
        return graines[-1]

    assert lance(banc, "ecrire", graine("un.avi"), 25, 80, 6, 32, 24)[0] == 0
    assert lance(petit, "ecrire", graine("segments.avi"), 25, 90, 14, 32, 24)[0] == 0
    assert lance(banc, "abandon", graine("arrete.avi"), 25, 80, 5, 32, 24)[0] == 0
    assert lance(banc, "ecrire", graine("ntsc.avi"), 29.97, 60, 3, 24, 16)[0] == 0
    for nom, options in (("f420.avi", ["-c:v", "mjpeg", "-pix_fmt", "yuvj420p"]), ("f444.avi", ["-c:v", "mjpeg", "-pix_fmt", "yuvj444p"]),
                         ("rvb24.avi", ["-c:v", "rawvideo", "-pix_fmt", "bgr24"]), ("rvb32.avi", ["-c:v", "rawvideo", "-pix_fmt", "bgra"]),
                         ("mpeg4.avi", ["-c:v", "mpeg4"])):
        r = subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=32x24:rate=5", "-frames:v", "3", *options,
                            graine(nom)], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr
    assert open(graines[1], "rb").read().count(b"AVIX") >= 2
    exe = compile_(tmp_path, "fuzz", [os.path.join(HERE, "banc_video_fuzz.cpp"), AVI, TRANSPORT, CODECS], "-O1", "-g",
                   "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined")
    # La fausse pile d'ASan (detect_stack_use_after_return) ralentit les longues séries : les exceptions ne lui rendent pas
    # ses cadres. Au-delà d'un gigaoctet, une allocation est une faute.
    env = dict(os.environ, ASAN_OPTIONS="detect_stack_use_after_return=0:max_allocation_size_mb=1024")
    for g in (1, 2, 3):
        r = subprocess.run([exe, "12000", str(g), str(tmp_path / "travail.avi"), *graines], capture_output=True, text=True,
                           timeout=1200, env=env)
        assert r.returncode == 0 and r.stderr == "", r.stdout[-2000:] + r.stderr[-4000:]
        ouverts, refus = (int(x) for x in r.stdout.split()[0:3:2])
        assert ouverts > 1000 and refus > 1000, r.stdout


# --- la caméra sous Linux, contre de fausses caméras V4L2 -----------------------------------------------------------------

def banc_v4l2(d, *flags, source=None, name="banc_v4l2"):
    return compile_(d, name, [os.path.join(HERE, "banc_video_v4l2.cpp"), source or TRANSPORT, AVI, CODECS], "-O1", "-g", "-U_FORTIFY_SOURCE",
                    "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror", *flags, WRAP)


@pytest.fixture(scope="module")
def v4l2(tmp_path_factory):
    return banc_v4l2(tmp_path_factory.mktemp("banc_v4l2"))


@pytest.mark.parametrize("partie", ["liste", "cadence", "fautes"])
def test_v4l2_parties(v4l2, partie):
    """liste : les nœuds qui sont des caméras, dans l'ordre de leur numéro — ni le nœud de métadonnées d'une caméra UVC,
    ni une sortie, ni une capture sans flux, ni un nœud interdit, ni ce qui n'est pas « videoN » ; un pilote d'avant
    device_caps compris ; un nom qui remplit tout son champ. Le choix d'une caméra : la première, un numéro, son chemin,
    une part de son nom sans la casse ; une inconnue, la liste en réponse ; un nœud interdit, l'accès en réponse ;
    aucune caméra.
    cadence : la dernière image, celles arrivées entre-temps sautées et comptées, le temps de leur arrivée ; plus
    d'image : faux au bout du délai ; fermée : le dire.
    fautes : les images marquées en erreur par le pilote, trop courtes, ou MJPEG coupées en route sont sautées, sans
    erreur ni image grise.
    Chaque partie finit par la discipline : tout descripteur fermé, tout tampon rendu, aucune faute vue."""
    code, out, err = lance(v4l2, partie)
    assert code == 0 and err == "", out + err


@pytest.mark.parametrize("cas", ["pollerr", "enodev"])
def test_v4l2_debranchee(v4l2, cas):
    """Débranchée en route (poll qui dit POLLERR, ou DQBUF qui dit ENODEV) : les images d'avant, puis l'erreur, qui
    reste."""
    code, out, err = lance(v4l2, "panne", cas)
    assert code == 0 and err == "" and "5 images, puis « la caméra « Fragile » ne répond plus : débranchée ? »" in out, out + err


@pytest.mark.parametrize("camera,demande,attendu", [
    ("c920", (0, 0, 0), "MJPG 1920x1080 30.00"),           # la plus grande taille lisible (pas le H264 4K), à sa plus haute cadence
    ("c920", (1280, 720, 0), "YUYV 1280x720 30.00"),       # à cadence égale, le non compressé
    ("c920", (1280, 720, 25), "MJPG 1280x720 24.00"),      # la cadence la plus proche, quel qu'en soit le format
    ("c920", (1920, 1080, 29.97), "MJPG 1920x1080 29.97"),  # 1001/30000 : la cadence NTSC exacte
    ("c920", (1000, 600, 0), "YUYV 1280x720 30.00"),       # la taille la plus proche
    ("c920", (3840, 2160, 0), "MJPG 1920x1080 30.00"),     # trop grande : la plus grande lisible
    ("pas", (333, 250, 12.5), "NV12 320x248 12.50"),       # pas à pas : la demande ramenée au pas ; cadence continue
    ("pas", (0, 0, 0), "NV12 1280x960 60.00"),
    ("pas", (5000, 5000, 100), "NV12 1280x960 60.00"),
    ("muette", (0, 0, 0), "YUYV 800x600 25.00"),           # ni tailles ni cadences dites : les siennes
    ("muette", (1024, 768, 0), "YUYV 1024x768 25.00"),
    ("sansparm", (0, 0, 0), "UYVY 720x576 25.00"),         # sans V4L2_CAP_TIMEPERFRAME : la cadence de sa liste
])
def test_v4l2_choix_du_mode(v4l2, camera, demande, attendu):
    """Le mode le plus proche de la demande : la taille d'abord, puis la cadence, puis le format (non compressé d'abord) ;
    0 laisse la caméra choisir sa plus grande taille, à sa plus haute cadence."""
    code, out, err = lance(v4l2, "choix", camera, *demande)
    assert code == 0 and err == "", out + err
    assert out.splitlines()[0].endswith(" | " + attendu), out


def mire(w, h):
    x = np.arange(w)[None, :].repeat(h, 0)
    y = np.arange(h)[:, None].repeat(w, 1)
    img = np.stack([x * 255 // (w - 1), y * 255 // (h - 1), ((x + y) * 4) % 256], -1).astype(np.uint8)
    for i, c in enumerate([(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255), (0, 0, 0), (255, 255, 0)]):
        img[4:12, 4 + 10 * i:12 + 10 * i] = c
    return img


def lignes(plan, stride):
    """Un plan d'octets, ses lignes complétées jusqu'à stride (ce que dit bytesperline)."""
    p = plan.reshape(plan.shape[0], -1)
    out = np.zeros((p.shape[0], stride), np.uint8)
    out[:, :p.shape[1]] = p
    return out.tobytes()


def sans_dht(jpeg):
    """Un JPEG sans ses tables de Huffman, comme l'envoient les caméras MJPEG (les tables de l'annexe K sont sous-entendues)."""
    out, at = bytearray(jpeg[:2]), 2
    while at < len(jpeg):
        marker = jpeg[at + 1]
        if marker == 0xDA:
            out += jpeg[at:]
            break
        n = struct.unpack(">H", jpeg[at + 2:at + 4])[0]
        if marker != 0xC4:
            out += jpeg[at:at + 2 + n]
        at += 2 + n
    assert b"\xff\xc4" not in bytes(out[:out.find(b"\xff\xda")])
    return bytes(out)


def brut(fmt, rgb, marge):
    """Les octets qu'enverrait une caméra dans ce format, et l'image que OpenCV en tire."""
    h, w = rgb.shape[:2]
    if fmt in ("YUYV", "UYVY"):
        yuyv = cv2.cvtColor(rgb, cv2.COLOR_RGB2YUV_YUY2)
        if fmt == "YUYV":
            return lignes(yuyv, w * 2 + marge), cv2.cvtColor(yuyv, cv2.COLOR_YUV2RGB_YUY2)
        uyvy = np.ascontiguousarray(yuyv[..., ::-1])
        return lignes(uyvy, w * 2 + marge), cv2.cvtColor(uyvy, cv2.COLOR_YUV2RGB_UYVY)
    if fmt in ("NV12", "YU12"):
        i420 = cv2.cvtColor(rgb, cv2.COLOR_RGB2YUV_I420)
        Y, U, V = i420[:h], i420[h:h + h // 4].reshape(h // 2, w // 2), i420[h + h // 4:].reshape(h // 2, w // 2)
        stride = w + marge
        if fmt == "NV12":
            uv = np.stack([U, V], -1).reshape(h // 2, w)
            return lignes(Y, stride) + lignes(uv, stride), cv2.cvtColor(np.vstack([Y, uv]), cv2.COLOR_YUV2RGB_NV12)
        return lignes(Y, stride) + lignes(U, stride // 2) + lignes(V, stride // 2), cv2.cvtColor(i420, cv2.COLOR_YUV2RGB_I420)
    if fmt == "RGB3":
        return lignes(rgb, w * 3 + marge), rgb
    if fmt == "BGR3":
        return lignes(rgb[..., ::-1], w * 3 + marge), rgb
    if fmt == "GREY":
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        return lignes(g, w + marge), np.stack([g] * 3, -1)
    ok, jpeg = cv2.imencode(".jpg", rgb[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90])
    assert ok
    ref = cv2.imdecode(jpeg, cv2.IMREAD_COLOR)[..., ::-1]
    return (sans_dht(jpeg.tobytes()) if fmt == "MJPG" else jpeg.tobytes()), ref


@pytest.mark.parametrize("fmt,marge", [("YUYV", 0), ("YUYV", 32), ("UYVY", 0), ("UYVY", 8), ("NV12", 0), ("NV12", 16), ("YU12", 0), ("YU12", 16),
                                       ("RGB3", 0), ("RGB3", 4), ("BGR3", 0), ("GREY", 0), ("GREY", 12), ("MJPG", 0), ("JPEG", 0)])
def test_v4l2_formats(v4l2, tmp_path, fmt, marge):
    """Les neuf formats que Filaire lit, convertis en RVBA comme OpenCV les convertit (BT.601, de 16 à 235) à 3 niveaux
    près, les lignes complétées par le pilote comprises ; le MJPEG sans tables de Huffman, comme le JPEG qui les a."""
    w, h = 96, 64
    rgb = mire(w, h)
    data, ref = brut(fmt, rgb, marge)
    entree, sortie = tmp_path / "entree.bin", tmp_path / "sortie.rgba"
    entree.write_bytes(data)
    code, out, err = lance(v4l2, "brut", fmt, w, h, entree, sortie, marge)
    assert code == 0 and err == "", out + err
    assert f"format : {fmt} {w}x{h} 30.00 ; image : 1 ({w}x{h})" in out, out
    img = np.frombuffer(sortie.read_bytes(), np.uint8).reshape(h, w, 4)
    ecart = np.abs(img[..., :3].astype(int) - ref.astype(int))
    assert ecart.max() <= 3 and ecart.mean() < 1, (fmt, ecart.max(), ecart.mean())
    assert (img[..., 3] == 255).all()


@pytest.mark.parametrize("cas,attendu", [
    ("prise", "la caméra « Rétive » est déjà prise par un autre programme"),
    ("acces", "accès refusé à « {dir}/video0 » : l'utilisateur doit être du groupe « video » (sudo usermod -aG video $USER, puis une nouvelle session)"),
    ("absente", "aucune caméra n'est branchée (« Lister les caméras » rend une liste vide)"),
    ("sansflux", "aucune caméra n'est branchée (« Lister les caméras » rend une liste vide)"),
    ("illisible", "la caméra « Rétive » n'envoie aucun format que Filaire lit (H264, SGRB)"),
    ("impose", "la caméra « Rétive » impose le format H264, que Filaire ne lit pas"),
    ("sfmt", "la caméra « Rétive » refuse le format YUYV 320 × 240 : Invalid argument"),
    ("memoire", "la caméra « Rétive » n'a pas assez de mémoire pour ses images"),
    ("usb", "la caméra « Rétive » ne peut pas démarrer : prise par un autre programme, ou bande passante USB épuisée"),
    ("streamon", "la caméra « Rétive » refuse de démarrer : Input/output error"),
    ("mmap", "la caméra « Rétive » refuse de partager sa mémoire : Cannot allocate memory"),
])
def test_v4l2_refus(v4l2, cas, attendu):
    """Ce que le pilote refuse, dit en français ; et, refusée à n'importe quelle étape, la caméra rend tout ce qu'elle
    avait pris (descripteur, tampons partagés, tampons du pilote)."""
    code, out, err = lance(v4l2, "refus", cas)
    assert code == 0 and err == "", out + err
    premiere = out.splitlines()[0]
    assert premiere.startswith("refus : ")
    dossier = premiere.split("« ")[1].rsplit("/video0", 1)[0] if cas == "acces" else ""
    assert premiere == "refus : " + attendu.format(dir=dossier), premiere


def test_v4l2_sous_asan(tmp_path):
    """Tout le banc sous ASan et UBSan : aucun accès hors des tampons du pilote, aucune course sur l'image partagée entre
    le fil de capture et le lecteur."""
    exe = banc_v4l2(tmp_path, "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined", name="banc_san")
    code, out, err = lance(exe, "tout")
    assert code == 0 and err == "", out + err


@pytest.mark.parametrize("avant,apres,attendu", [
    # Sans STREAMOFF, REQBUFS(0) arrive en plein flux.
    ("            (void)xioctl(fd_, VIDIOC_STREAMOFF, &type);\n", "", "REQBUFS(0) en plein flux"),
    # Sans munmap, le pilote garde ses tampons (EBUSY) et le descripteur se ferme sur eux.
    ("            if (b.data != MAP_FAILED) ::munmap(b.data, b.length);\n", "            (void)b;\n", "REQBUFS(0) avec des tampons encore partagés"),
    # Sans rendre le tampon au pilote, les images cessent après les quatre premières.
    ("            if (xioctl(fd_, VIDIOC_QBUF, &b) != 0) {\n                lost();", "            if (false) {\n                lost();",
     "les images arrivées entre-temps sont sautées"),
    # Sans fermer le descripteur.
    ("        ::close(fd_);\n        fd_ = -1;", "        fd_ = -1;", "tous les descripteurs fermés"),
    # Sans chercher le marqueur de fin, une image MJPEG coupée serait rendue à moitié grise.
    ("if (used < 4 || !hasEnd(data, used)) return false;", "if (used < 4) return false;", "les images fautives sont sautées"),
    # Sans device_caps, le nœud de métadonnées passerait pour une caméra.
    ("return (cap.capabilities & V4L2_CAP_DEVICE_CAPS) ? cap.device_caps : cap.capabilities;", "return cap.capabilities;", "la liste"),
    # Sans le nœud interdit mis de côté, « aucune caméra » au lieu de l'accès refusé.
    ("if (named || (all.empty() && !refused.empty())) fail(denied(named ? which : refused.front()));", "", "le nœud interdit"),
])
def test_v4l2_le_faux_voit_ce_qu_on_lui_retire(tmp_path, avant, apres, attendu):
    """Le banc n'est pas complaisant : sans ce qui compte, il échoue."""
    source = open(TRANSPORT, encoding="utf-8").read()
    assert source.count(avant) == 1, avant
    (tmp_path / "video_transport.cpp").write_text(source.replace(avant, apres), encoding="utf-8")
    exe = banc_v4l2(tmp_path, "-Wno-unused-function", "-Wno-unused-variable", "-Wno-unused-but-set-variable", source=str(tmp_path / "video_transport.cpp"), name="mutant")
    r = subprocess.run([exe, "tout"], capture_output=True, timeout=300)
    out = r.stdout.decode("utf-8", "replace")
    assert r.returncode != 0 and attendu in out, out[-3000:]


# --- la caméra et la lecture sous Windows, contre un faux Media Foundation ------------------------------------------------

def banc_mf(d, *flags, source=None, name="banc_mf"):
    """Le banc Windows : video_transport.cpp (ou sa copie altérée, incluse par le banc) compilé pour Windows, contre les
    en-têtes factices ; l'AVI et les codecs, pour Linux."""
    inclus = ["-I", os.path.dirname(source)] if source else []
    return compile_(d, name, [os.path.join(HERE, "banc_video_windows.cpp"), AVI, CODECS], *inclus, "-O1", "-g", "-I", WINSTUB, *flags)


@pytest.fixture(scope="module")
def mf(tmp_path_factory):
    return banc_mf(tmp_path_factory.mktemp("banc_mf"), "-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Werror")


@pytest.mark.parametrize("partie", ["liste", "cadence", "battements", "changement", "fichier", "sansmf"])
def test_mf_parties(mf, partie):
    """liste : les caméras que Media Foundation énumère, leurs noms en UTF-8 (accents compris), « caméra 2 » pour celle
    qui n'en a pas, leurs liens ; le choix parmi elles ; aucune caméra ; Windows qui refuse de les dire. COM, déjà ouvert
    en STA par le programme, n'y est pas touché : tout se fait sur un fil à part.
    cadence : la dernière image et les sautées ; une caméra qui se tait, fermée quand même : sa source éteinte au bout de
    deux secondes, ce qui libère la lecture en attente.
    battements : les lectures sans image (STREAMTICK) passées. changement : la caméra change de taille en route, la sortie
    RGB32 suit, son format le dit.
    fichier : un MP4 que Windows lit — sa taille, sa cadence, ses images, sa durée, son codec ; chaque image à sa place ;
    les sauts, d'une image clé à l'image voulue, en avant et en arrière ; la fin ; fermée. Un AVI en MJPEG lu par
    Filaire, sans Media Foundation ; un AVI d'un autre codec, par Media Foundation. Absente, d'un format inconnu,
    abîmée en route, sans décodeur : les messages.
    sansmf : une édition N de Windows, sans Media Foundation : ni caméra, ni vidéo, et le dire.
    Chaque partie finit par la discipline : tout objet COM rendu (aucun une fois de trop), toute mémoire de
    CoTaskMemAlloc libérée, COM et Media Foundation refermés autant de fois qu'ouverts, rien d'appelé sur un fil où COM
    n'est pas ouvert ni d'un autre fil que celui du lecteur, tout tampon déverrouillé, toute source éteinte."""
    code, out, err = lance(mf, partie)
    assert code == 0 and err == "", out + err


@pytest.mark.parametrize("mode,marge", [("2d", 0), ("2d", 12), ("2dinverse", 12), ("contigu", 8), ("contiguinverse", 20), ("sanspas", 0)])
def test_mf_images(mf, mode, marge):
    """Les images RGB32 de Media Foundation, en RVBA de haut en bas, opaques, chaque pixel à sa place : par IMF2DBuffer
    (pas positif, ou négatif pour une image de bas en haut), ou par le tampon contigu et le pas du type
    (MF_MT_DEFAULT_STRIDE, négatif de bas en haut, ou absent) ; les lignes complétées comprises."""
    code, out, err = lance(mf, "images", mode, marge)
    assert code == 0 and err == "" and "5 images conformes" in out, out + err


@pytest.mark.parametrize("camera,demande,attendu", [
    ("c920", (0, 0, 0), "MJPG 1920x1080 29.97"),     # la plus grande : le H264, plus rapide, que Windows ne convertit pas ici, puis le MJPEG
    ("c920", (1280, 720, 0), "MJPG 1280x720 30.00"),
    ("c920", (1280, 720, 10), "YUY2 1280x720 10.00"),
    ("c920", (640, 480, 0), "YUY2 640x480 30.00"),
    ("c920", (640, 480, 15), "NV12 640x480 15.00"),
    ("h264", (0, 0, 0), "YUY2 1280x720 30.00"),
    ("rvb", (0, 0, 0), "RGB32 320x240 25.00"),
])
def test_mf_choix_du_mode(mf, camera, demande, attendu):
    """Le type natif le plus proche de la demande, puis la sortie en RGB32 ; un type que Windows ne sait pas convertir
    laisse la place au suivant."""
    code, out, err = lance(mf, "choix", camera, *demande)
    assert code == 0 and err == "" and out.splitlines()[0] == "Caméra | " + attendu, out + err


@pytest.mark.parametrize("cas,attendu", [
    ("drapeau", "ne répond plus : débranchée ?"),
    ("debranchee", "ne répond plus : débranchée ?"),
    ("preemptee", "ne répond plus : une autre application l'a prise"),
    ("autre", "ne répond plus : erreur 0x8007001F"),
    ("fin", "a cessé d'envoyer des images"),
])
def test_mf_panne(mf, cas, attendu):
    """La caméra qui lâche en route : le drapeau d'erreur seul, l'appareil invalidé (débranchée), préempté par une autre
    application, une autre erreur, la fin du flux."""
    code, out, err = lance(mf, "panne", cas)
    assert code == 0 and err == "" and f"5 images, puis « la caméra « Fragile » {attendu} »" in out, out + err


@pytest.mark.parametrize("cas,attendu", [
    ("acces", "la caméra « Rétive » ne s'ouvre pas : Windows en refuse l'accès (Paramètres > Confidentialité > Caméra : autoriser les applications de bureau)"),
    ("prise", "la caméra « Rétive » ne s'ouvre pas : elle est prise par un autre programme"),
    ("lecteur", "la caméra « Rétive » ne s'ouvre pas : erreur 0x80004005"),
    ("aucunformat", "la caméra « Rétive » ne dit aucun format d'image"),
    ("inconvertible", "la caméra « Rétive » : Windows ne sait pas convertir ses images en RVB : format d'image refusé"),
    ("demarrage", "Media Foundation ne démarre pas : erreur 0xC00D36B0"),
])
def test_mf_refus(mf, cas, attendu):
    """Ce que Windows refuse, dit en français ; et, refusée à n'importe quelle étape, la caméra rend tout et éteint sa
    source."""
    code, out, err = lance(mf, "refus", cas)
    assert code == 0 and err == "" and out.splitlines()[0] == "refus : " + attendu, out + err


def test_mf_sous_asan(tmp_path):
    """Tout le banc Windows sous ASan et UBSan."""
    exe = banc_mf(tmp_path, "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined", name="banc_mf_san")
    code, out, err = lance(exe, "tout")
    assert code == 0 and err == "", out[-3000:] + err[-3000:]


@pytest.mark.parametrize("avant,apres,attendu", [
    # Sans éteindre la source quand le lecteur n'a pas pu être créé.
    ("            if (source) source->Shutdown();\n        }\n    };", "        }\n    };", "une source rendue sans avoir été éteinte"),
    # COM jamais refermé.
    ("        if (comOpen_) api_.coUninit();\n    }\n    const Api& functions()", "    }\n    const Api& functions()", "COM refermé sur chaque fil"),
    # Media Foundation jamais refermé.
    ("        api_.shutdown();\n        if (comOpen_)", "        if (comOpen_)", "Media Foundation refermé autant de fois qu'ouvert"),
    # Les noms des caméras jamais libérés.
    ("        api_.coFree(s);\n        return r;", "        return r;", "toute la mémoire de CoTaskMemAlloc libérée"),
    # Le tampon 2D jamais déverrouillé.
    ("            two->Unlock2D();\n", "", "un tampon détruit encore verrouillé"),
    # La source gardée par close() sans AddRef : rendue une fois de trop.
    ("                if (s) s->AddRef();", "", "Release d'un objet déjà détruit"),
    # Le pas négatif ignoré : l'image d'une vidéo, de bas en haut en mémoire, serait rendue à l'envers.
    ("        const std::uint8_t* first = step < 0 ? data + span * (h - 1) : data;", "        const std::uint8_t* first = data;", "à sa place"),
    # Sans la conversion par Media Foundation, aucun type natif ne se convertit en RGB32.
    ("config->SetUINT32(kEnableVideoProcessing, 1);\n            if (ok(hr)) hr = a.readerFromSource", "config->SetUINT32(kEnableVideoProcessing, 0);\n            if (ok(hr)) hr = a.readerFromSource",
     "Windows ne sait pas convertir ses images"),
])
def test_mf_le_faux_voit_ce_qu_on_lui_retire(tmp_path, avant, apres, attendu):
    """Le faux Media Foundation n'est pas complaisant : sans ce qui compte, le banc échoue."""
    source = open(TRANSPORT, encoding="utf-8").read()
    assert source.count(avant) == 1, avant
    (tmp_path / "video_transport.cpp").write_text(source.replace(avant, apres), encoding="utf-8")
    (tmp_path / "video_transport.h").write_text(open(os.path.join(RESOURCES, "video_transport.h"), encoding="utf-8").read(), encoding="utf-8")
    exe = banc_mf(tmp_path, source=str(tmp_path / "video_transport.cpp"), name="mutant")
    r = subprocess.run([exe, "tout"], capture_output=True, timeout=300)
    out = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")   # une exception non rattrapée écrit sur stderr
    assert r.returncode != 0 and attendu in out, out[-3000:]


# --- la compilation --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("compiler", ["g++", "clang++"])
def test_compilation_sans_avertissement(compiler, tmp_path):
    """Le transport et l'AVI se compilent sans le moindre avertissement, sous Linux et (contre les en-têtes factices)
    sous Windows ; et après les macros de <windows.h> (min, max, near, far…)."""
    if not shutil.which(compiler):
        pytest.skip(compiler + " absent")
    for source in (TRANSPORT, AVI):
        r = subprocess.run([compiler, "-std=c++17", "-O2", *WARNINGS, "-I", RESOURCES, "-c", "-o", os.devnull, source], capture_output=True, text=True,
                           timeout=600)
        assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
        # Le <stdio.h> de Windows déclare _wfopen et les positions de 64 bits : les en-têtes factices aussi.
        r = subprocess.run([compiler, "-std=c++17", "-fsyntax-only", *WARNINGS, "-D_WIN32=1", "-I", RESOURCES, "-I", WINSTUB, "-include",
                            os.path.join(WINSTUB, "stdio_win.h"), source], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
    avant = tmp_path / "avant.h"
    avant.write_text("".join(f"#include <{h}>\n" for h in ("algorithm", "array", "cmath", "cstdlib", "cstring", "string", "utility", "vector",
                                                             "cstddef", "cstdint", "stdexcept", "memory", "atomic", "chrono", "new", "cerrno",
                                                             "thread", "mutex", "condition_variable", "future", "functional", "filesystem")))
    for source in (TRANSPORT, AVI):
        r = subprocess.run([compiler, "-std=c++17", "-fsyntax-only", "-I", RESOURCES, "-include", str(avant), "-include",
                            os.path.join(WINSTUB, "macros_hostiles.h"), source], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr[:4000]
