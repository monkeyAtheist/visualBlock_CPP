"""La famille Vidéo dans les VI (0.51) : les types « caméra » et « vidéo », deux références ; les onze blocs des groupes
« Caméra » et « Fichier vidéo » ; l'AVI que les programmes écrivent, relu par FFmpeg, OpenCV et par eux-mêmes ; les
erreurs −16 (caméra, vidéo) et −3 (fichier) ; ce que l'analyse refuse ; le format 36 des VI ; l'exemple DemoVideo ; le
CMakeLists.txt du code généré.

Il n'y a pas de caméra ici : « Lister les caméras » rend une liste vide, et « Ouvrir une caméra » lève l'erreur −16, que
les essais attrapent. La caméra elle-même s'essaie au plus près, contre de fausses caméras V4L2 et un faux Media
Foundation, dans tests/test_video_transport.py.

    python3 -m pytest tests/test_video.py
"""
import json
import os
import shutil
import subprocess

import pytest

from harness import ROOT, Server
from test_arrays import strict
from test_clusters import types_json
from test_core import cli, make_project, node, wire
from test_image import couleur, pixels
from test_variables import var
from test_web import Plan, essai, lance, valeurs

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as _f:
    _DATA = json.load(_f)

FAMILLE = [b for b in _DATA["blocks"] if b["category"] == "Vidéo"]
GROUPES = {
    "Caméra": ["video.cameras", "video.camera_open", "video.camera_read", "video.camera_info", "video.camera_close"],
    "Fichier vidéo": ["video.create", "video.write", "video.open", "video.read", "video.info", "video.close"],
}
FFPROBE = shutil.which("ffprobe")


# --- le catalogue ------------------------------------------------------------------------------------------------------

def test_catalogue():
    """La famille, après Image : deux groupes, dans l'ordre de la palette ; chaque bloc demande fl_video.h et se décrit.
    Une caméra ou une vidéo reçue ressort d'un bloc (pour ordonner la suite), sauf de ceux qui la ferment ; « Lire
    l'image de la caméra » attend."""
    categories = _DATA["categories"]
    assert categories[categories.index("Image") + 1] == "Vidéo"
    assert [b["id"] for b in FAMILLE] == [i for g in GROUPES.values() for i in g]
    assert list(dict.fromkeys(b["group"] for b in FAMILLE)) == list(GROUPES)
    for b in FAMILLE:
        assert b["includes"] == ['"fl_video.h"'], b["id"]
        assert b["description"] and b["keywords"], b["id"]
        # Ce qui peut échouer le dit : −16, ou −3 pour le fichier.
        assert ("−16" in b["description"]) == (b["id"] not in ("video.camera_close", "video.close")), b["id"]
        recue = [p for p in b.get("inputs", []) if p["type"] in ("camera", "video")]
        sorties = [p["id"] for p in b.get("outputs", [])]
        if recue and not b["id"].endswith("close"):
            assert sorties[0] == "out", b["id"]
    assert [b["id"] for b in FAMILLE if b.get("waits")] == ["video.camera_read"]


# --- tous les blocs -------------------------------------------------------------------------------------------------------

def test_chaque_bloc_se_compile(tmp_path):
    """Le code de chaque bloc se compile sans le moindre avertissement avec g++ et clang++, et après les macros de
    <windows.h> : un VI qui les contient tous, câblés au plus simple, et que l'on n'exécute pas."""
    nodes = [node("cam", "video.camera_open", 0, 0), node("vid", "video.open", 0, 100), node("img", "image.new", 0, 200)]
    wires = []
    sources = {"camera": ("cam", "out"), "video": ("vid", "out"), "image": ("img", "out")}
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

def test_ecrire_relire(tmp_path):
    """Trois images écrites à 10 i/s ; la vidéo fermée rend son chemin, qui la rouvre : sa taille, sa cadence, ses
    images, sa durée, son codec ; une image relue, proche de celle écrite ; la suivante ; la fin. FFmpeg et OpenCV lisent
    le fichier. Une vidéo est une référence : ses copies sont la même vidéo (les images ajoutées par l'une se comptent
    dans l'autre)."""
    film = str(tmp_path / "film.avi")
    p = Plan()
    v = p.bloc("video.create", path=film, fps=10.0, quality=90)
    imgs, cur = [], (v, "out")
    for c in (0xFF2040A0, 0xFFA04020, 0xFF20A040):
        im = p.bloc("image.new", width=64, height=48, color=couleur(p, c))
        imgs.append(im)
        cur = (p.bloc("video.write", video=cur, image=(im, "out")), "out")
    # Une copie du fil : la même vidéo.
    autre = p.bloc("video.write", video=(v, "out"), image=(imgs[0], "out"))
    p.sortie("écrites", (p.bloc("video.write", video=cur, image=(imgs[2], "out")), "count"))
    info_w = p.bloc("video.info", video=(autre, "out"))
    p.sortie("écrites jusque-là", (info_w, "frames"))
    ferme = p.bloc("video.close", video=(info_w, "out"))
    p.sortie("chemin", (ferme, "path"))
    o = p.bloc("video.open", path=(ferme, "path"))
    info = p.bloc("video.info", video=(o, "out"))
    for name, pin in (("largeur", "width"), ("hauteur", "height"), ("cadence", "fps"), ("images", "frames"), ("durée", "duration"), ("codec", "codec")):
        p.sortie(name, (info, pin))
    r = p.bloc("video.read", video=(info, "out"), index=1)
    p.sortie("numéro lu", (r, "number"))
    p.sortie("écart moyen", (p.bloc("image.compare", a=(r, "image"), b=(imgs[1], "out")), "mean"))
    r2 = p.bloc("video.read", video=(r, "out"), index=-1)
    p.sortie("suivante", (r2, "number"))
    r3 = p.bloc("video.read", video=(r2, "out"), index=40)
    p.sortie("fin", (r3, "end"))
    p.sortie("vide après la fin", (p.bloc("image.size", image=(r3, "image")), "width"))
    p.bloc("video.close", video=(r3, "out"))
    p.sortie("caméras", (p.bloc("video.cameras"), "names"))
    nodes, wires, variables = p.vi()
    d = make_project(str(tmp_path), {"Main": (nodes, wires, variables)})
    lignes, out = lance(d)
    v = valeurs(lignes)
    assert v["chemin"] == film and v["écrites jusque-là"] in ("4", "5"), out
    assert (v["largeur"], v["hauteur"], v["cadence"], v["images"], v["durée"], v["codec"]) == ("64", "48", "10", "5", "0.5", "MJPG"), out
    assert (v["numéro lu"], v["suivante"], v["fin"], v["vide après la fin"]) == ("1", "2", "true", "0"), out
    assert float(v["écart moyen"]) < 2 and v["caméras"] == "[]", out
    c = cv2.VideoCapture(film)
    lues = 0
    while c.read()[0]:
        lues += 1
    assert lues == 5 and c.get(cv2.CAP_PROP_FPS) == 10.0
    if FFPROBE:
        r = subprocess.run([FFPROBE, "-v", "error", "-count_frames", "-show_entries", "stream=codec_name,width,height,nb_read_frames", "-of", "csv=p=0",
                            film], capture_output=True, text=True, timeout=120)
        assert r.stdout.strip() == "mjpeg,64,48,5", r.stdout + r.stderr
    strict(d)


def test_erreurs(tmp_path):
    """Les erreurs d'un bloc Vidéo : −16 (pas de caméra, lire une vidéo qu'on écrit, écrire dans une vidéo qu'on lit, une
    image d'une autre taille, une vidéo qui n'est pas un AVI hors de Windows, une cadence, une qualité ou une taille
    impossibles) ; −3 pour le fichier lui-même ; −15 pour une image vide, comme dans la famille Image. Le message dit ce
    qui ne va pas."""
    (tmp_path / "film.mp4").write_bytes(b"\0\0\0\x18ftypmp42" + b"\0" * 64)
    lu = str(tmp_path / "lu.avi")
    w = cv2.VideoWriter(lu, cv2.VideoWriter_fourcc(*"MJPG"), 10, (16, 12))
    for _ in range(3):
        w.write(np.zeros((12, 16, 3), np.uint8))
    w.release()
    ecrit = str(tmp_path / "ecrit.avi")
    cas = []

    def un(code, attendu, construit):
        plan = Plan(f"p{len(cas)}_")
        construit(plan)
        cas.append((str(code), attendu, essai(len(cas), plan)))

    def video_ecrite(p, nom):
        v = p.bloc("video.create", path=str(tmp_path / nom), fps=5.0, quality=80)
        return p.bloc("video.write", video=(v, "out"), image=(p.bloc("image.new", width=16, height=12), "out"))

    un(-16, "aucune caméra n'est branchée (« Lister les caméras » rend une liste vide)", lambda p: p.bloc("video.camera_open"))
    un(-16, "la taille demandée à la caméra est impossible", lambda p: p.bloc("video.camera_open", width=-1))
    un(-16, "la cadence demandée à la caméra va de 0 (celle de la caméra) à 1000 images par seconde", lambda p: p.bloc("video.camera_open", fps=5000.0))
    un(-3, f"impossible d'ouvrir la vidéo « {tmp_path / 'absente.avi'} » : introuvable",
       lambda p: p.bloc("video.open", path=str(tmp_path / "absente.avi")))
    un(-3, "impossible de créer la vidéo", lambda p: p.bloc("video.create", path=str(tmp_path / "nulle part" / "x.avi")))
    un(-16, f"« {tmp_path / 'film.mp4'} » n'est pas un AVI : un MP4, un MOV ou un WMV ne se lit que sous Windows",
       lambda p: p.bloc("video.open", path=str(tmp_path / "film.mp4")))
    un(-16, "la cadence d'une vidéo va de 0,01 à 1000 images par seconde", lambda p: p.bloc("video.create", path=ecrit, fps=0.0))
    un(-16, "la qualité d'une vidéo va de 1 à 100", lambda p: p.bloc("video.create", path=ecrit, quality=101))
    un(-15, "l'image est vide : aucun bloc ne l'a encore produite",   # l'erreur de l'image, comme dans la famille Image
       lambda p: p.bloc("video.write", video=(p.bloc("video.create", path=str(tmp_path / "vide.avi")), "out"),
                        image=(p.bloc("image.new", width=0, height=0), "out")))
    un(-16, "les images d'une vidéo ont toutes la même taille : 16 × 12 comme la première, et non 12 × 16",
       lambda p: p.bloc("video.write", video=(video_ecrite(p, "tailles.avi"), "out"), image=(p.bloc("image.new", width=12, height=16), "out")))
    un(-16, f"la vidéo « {tmp_path / 'lue.avi'} » est en cours d'écriture : fermez-la, puis « Ouvrir une vidéo »",
       lambda p: p.bloc("video.read", video=(video_ecrite(p, "lue.avi"), "out")))
    un(-16, f"la vidéo « {lu} » est ouverte en lecture : « Créer une vidéo » en écrit une",
       lambda p: p.bloc("video.write", video=(p.bloc("video.open", path=lu), "out"), image=(p.bloc("image.new"), "out")))
    d = make_project(str(tmp_path), {"Main": ([c[2] for c in cas], [])})
    lignes, out = lance(d)
    assert len(lignes) == 2 * len(cas), out
    for k, (code_, debut, _) in enumerate(cas):
        assert lignes[2 * k] == code_ and debut in lignes[2 * k + 1], (k, lignes[2 * k:2 * k + 2], debut)
    strict(d)


# --- ce que l'analyse refuse ---------------------------------------------------------------------------------------------------

def test_refus(tmp_path):
    """Pas de tableau de caméras ni de vidéos ; pas de caméra dans un bloc qui n'est pas de la famille ; pas de constante
    de caméra ni de vidéo (variable globale) ; pas encore d'attribut de classe ; une entrée de caméra ou de vidéo
    câblée, toujours."""
    p = Plan()
    cam = p.bloc("video.camera_open")
    vid = p.bloc("video.open", path="x.avi")
    p.bloc("arr.build", e=(cam, "out"))
    p.bloc("sync.queue_obtain", element=(vid, "out"), max=0, name="")
    p.bloc("video.camera_info")
    p.bloc("video.read")
    nodes, wires, variables = p.vi()
    types = [{"id": "t1", "kind": "class", "name": "Banc", "fields": [{"id": "k", "name": "objectif", "type": "camera", "const": True}]}]
    d = types_json(make_project(str(tmp_path), {"Main": (nodes, wires, variables)},
                                globals=[{"id": "g1", "name": "webcam", "type": "camera", "const": True},
                                         {"id": "g2", "name": "film", "type": "video", "const": True}]), types)
    code, out = cli("check", d)
    assert code != 0, out
    for attendu in ("La variable globale « webcam » ne peut pas être une constante : une caméra s'ouvre pendant l'exécution, par « Ouvrir une caméra ».",
                    "La variable globale « film » ne peut pas être une constante : une vidéo s'ouvre pendant l'exécution, par « Créer une vidéo » ou "
                    "« Ouvrir une vidéo ».",
                    "« Construire un tableau » ne prend pas de caméra : seuls les blocs de la famille Vidéo s'en servent.",
                    "« Obtenir une file d'attente » ne prend pas de vidéo : seuls les blocs de la famille Vidéo s'en servent.",
                    "L'attribut « objectif » de la classe « Banc » : une caméra n'est pas encore permise comme attribut, qui est une valeur ou un objet.",
                    "L'entrée « caméra » de « Propriétés de la caméra » n'est pas câblée.",
                    "L'entrée « vidéo » de « Lire une image de la vidéo » n'est pas câblée."):
        assert attendu in out, (attendu, out)


# --- les formats --------------------------------------------------------------------------------------------------------------

def test_format_36(tmp_path):
    """Une variable de caméra ou de vidéo, ou la broche d'un nœud de code qui en est une, fait un VI au format 36 ; des
    blocs Vidéo seuls, non. Un VI au format 40 n'est pas lu (le 37 est celui du son, 0.52 ; le 38, celui du VI générique, 0.55 ;
    le 39, celui du dictionnaire, 0.56)."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    with Server(workspace=str(tmp_path)) as srv:
        def lit():
            with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
                return json.load(f)["format"]

        for variables in ([var("v1", "webcam", "camera")], [var("v1", "film", "video")]):
            data = {"format": 1, "description": "", "variables": variables, "diagram": {"nodes": [], "wires": []}}
            assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
            assert lit() == 36
        code = node("n1", "code", 0, 0, title="", text="", inputs=[{"id": "i1", "name": "c", "type": "camera"}], outputs=[])
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": {"diagram": {"nodes": [code], "wires": []}}})[0] == 200
        assert lit() == 36
        data = {"diagram": {"nodes": [node("n1", "video.open", 0, 0), node("n2", "video.info", 200, 0)], "wires": [wire(1, ("n1", "out"), ("n2", "video"))]}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        assert lit() < 36
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code_, out = cli("check", d)
    assert "plus récent que cette version de l'outil" in out, out


# --- l'exemple ------------------------------------------------------------------------------------------------------------------

def test_exemple_demovideo(tmp_path):
    """DemoVideo : 50 images d'un carré qui avance, écrites en AVI dans le dossier du projet, relues, comparées l'une à
    la suivante ; l'image du milieu en PNG. Sans caméra, la « Gestion d'erreur » le dit, et le reste a marché."""
    d = tmp_path / "DemoVideo"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoVideo"), d)
    code, out = cli("check", str(d))
    assert code == 0 and "aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(str(d))
    v = valeurs(lignes)
    assert v["film"] == "320 × 240, 25 i/s, 50 images, 2.0 s, MJPG", out
    assert 0.5 < float(v["écart moyen entre deux images"]) < 2, out
    assert v["caméras"] == "[]", out
    assert v["caméra"] == "pas de caméra : aucune caméra n'est branchée (« Lister les caméras » rend une liste vide)", out
    assert v["image du milieu"] == str(d / "sorties" / "milieu.png"), out
    milieu = pixels(v["image du milieu"])
    assert len(milieu) == 240 and len(milieu[0]) == 320
    r, g, b, a = milieu[120][165]   # le carré, à x = 10 + 5 × 25
    assert r > 200 and g > 150 and b < 90 and a == 255, milieu[120][165]
    c = cv2.VideoCapture(str(d / "sorties" / "film.avi"))
    n = 0
    while c.read()[0]:
        n += 1
    assert n == 50
    strict(str(d))


def test_cmake_du_code_genere(tmp_path):
    """Le CMakeLists.txt généré suffit à compiler l'exemple sans l'outil : l'AVI, le transport, les codecs de l'image
    sont dans ses sources ; les fils d'exécution (Threads) dans ses bibliothèques, la capture tournant sur le sien."""
    if not shutil.which("cmake"):
        pytest.skip("cmake absent")
    d = tmp_path / "DemoVideo"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoVideo"), d)
    code, out = cli("gen", str(d))
    assert code == 0, out
    gen = d / "build" / "gen"
    cmake = (gen / "CMakeLists.txt").read_text(encoding="utf-8")
    for source in ("video_transport.cpp", "video_avi.cpp", "image_codecs.cpp", "image_transport.cpp"):
        assert source in cmake, (source, cmake)
    assert "Threads::Threads" in cmake, cmake
    subprocess.run(["cmake", "-S", str(gen), "-B", str(gen / "out")], check=True, capture_output=True, timeout=300)
    subprocess.run(["cmake", "--build", str(gen / "out")], check=True, capture_output=True, timeout=900)
    r = subprocess.run([str(gen / "out" / "DemoVideo")], capture_output=True, text=True, timeout=120, cwd=str(d))
    assert r.returncode == 0 and "film = 320 × 240, 25 i/s, 50 images, 2.0 s, MJPG" in r.stdout, r.stdout + r.stderr
