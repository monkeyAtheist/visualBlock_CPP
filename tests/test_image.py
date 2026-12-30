"""La famille Image dans les VI (0.50) : le type « image », ses fichiers (PNG, BMP, JPEG), ses traitements, ses
tableaux, la visionneuse ; une image dans une file d'attente, un cluster, une variable globale ; ce que l'analyse
refuse (pas de tableau d'images, pas d'ordre, pas de constante) ; le format 35 des VI et le format 4 des types.

Les images que les programmes écrivent sont relues par PIL ; celles qu'ils lisent sont écrites par PIL. La capture de
l'écran ne se fait que sous Windows : ici, elle lève l'erreur −15, que les essais attrapent ; sa branche Windows
s'exécute contre un faux Windows dans tests/test_image_transport.py, avec les codecs.

    python3 -m pytest tests/test_image.py
"""
import io
import json
import os
import shutil
import subprocess

import pytest

from harness import ROOT, Server
from test_arrays import strict
from test_clusters import types_json
from test_core import cli, make_project, node, wire
from test_structures import generated, struct
from test_time_errors import frame
from test_variables import rd, var, wr
from test_web import Plan, essai, lance, valeurs

PILImage = pytest.importorskip("PIL.Image")

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as _f:
    _DATA = json.load(_f)

FAMILLE = [b for b in _DATA["blocks"] if b["category"] == "Image"]
GROUPES = {
    "Fichiers et capture": ["image.read", "image.write", "image.capture_screen", "image.capture_zone", "image.capture_window", "image.show"],
    "Créer et mesurer": ["image.new", "image.size", "image.pixel", "image.set_pixel", "image.histogram", "image.compare", "image.color",
                         "image.color_split"],
    "Transformer": ["image.crop", "image.resize", "image.rotate", "image.flip", "image.paste"],
    "Retoucher": ["image.gray", "image.threshold", "image.brightness_contrast", "image.blur", "image.edges", "image.negative", "image.rectangle",
                  "image.line"],
    "Tableaux": ["image.to_gray", "image.to_colors", "image.from_gray", "image.from_colors"],
}


def couleur(p, valeur):
    """Une constante U32, en hexadécimal : une couleur 0xAARRGGBB."""
    nid = p.suivant()
    p.pose(node(nid, "const.i32", 0, 0, value=valeur, type="u32", base="hex"))
    return (nid, "out")


def pixels(path):
    """Les pixels RVBA d'un fichier, lus par PIL : une liste de lignes de quadruplets."""
    with PILImage.open(path) as im:
        rgba = im.convert("RGBA")
        w, h = rgba.size
        data = list(rgba.get_flattened_data()) if hasattr(rgba, "get_flattened_data") else list(rgba.getdata())
    return [data[y * w:(y + 1) * w] for y in range(h)]


# --- le catalogue ------------------------------------------------------------------------------------------------------

def test_catalogue():
    """La famille, après les Fichiers : cinq groupes, dans l'ordre de la palette ; chaque bloc demande fl_image.h et se
    décrit. Une couleur est un entier U32 ; les tableaux, U8 (gris) ou U32 (couleurs)."""
    categories = _DATA["categories"]
    assert categories[categories.index("Fichiers") + 1] == "Image"
    assert [b["id"] for b in FAMILLE] == [i for g in GROUPES.values() for i in g]
    assert list(dict.fromkeys(b["group"] for b in FAMILLE)) == list(GROUPES)
    for b in FAMILLE:
        assert b["includes"] == ['"fl_image.h"'], b["id"]
        assert b["description"] and b["keywords"], b["id"]
        for pin in b.get("inputs", []) + b.get("outputs", []):
            if pin["name"] == "couleur":
                assert pin["type"] == "u32", (b["id"], pin)
    sorties = {b["id"]: [p["type"] for p in b.get("outputs", [])] for b in FAMILLE}
    assert sorties["image.to_gray"] == ["u8[][]"] and sorties["image.to_colors"] == ["u32[][]"] and sorties["image.histogram"] == ["i32[]"]


# --- tous les blocs -------------------------------------------------------------------------------------------------------

def test_chaque_bloc_se_compile(tmp_path):
    """Le code de chaque bloc, tel que le catalogue l'écrit, se compile sans le moindre avertissement avec g++ et
    clang++, et après les macros de <windows.h> : un VI qui les contient tous, câblés au plus simple, et que l'on
    n'exécute pas. Les images, les tableaux et la fenêtre passent d'un bloc à l'autre."""
    nodes = [node("src", "image.new", 0, 0), node("tab", "image.to_gray", 0, 100), node("col", "image.to_colors", 0, 200),
             node("fen", "system.window_active", 0, 300)]
    wires = [wire("s1", ("src", "out"), ("tab", "image")), wire("s2", ("src", "out"), ("col", "image"))]
    sources = {"image": ("src", "out"), "u8[][]": ("tab", "gray"), "u32[][]": ("col", "colors"), "window": ("fen", "out")}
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

def test_fichiers_traitements_et_tableaux(tmp_path):
    """Une image créée, dessinée, écrite en PNG, en BMP et en JPEG, relue, comparée ; ses traitements ; ses tableaux, et
    retour. Les fichiers écrits se relisent par PIL : le PNG et le BMP à l'identique, transparence comprise, le JPEG de
    près. Une image se copie comme une valeur : écrire un pixel sur une branche du fil ne change pas l'autre."""
    png, bmp, jpg = (str(tmp_path / f"essai.{e}") for e in ("png", "bmp", "jpg"))
    p = Plan()
    fond = p.bloc("image.new", width=40, height=30, color=couleur(p, 0xFF204060))
    rect = p.bloc("image.rectangle", {"filled": True}, image=(fond, "out"), x=5, y=5, width=10, height=8, color=couleur(p, 0xFFFF0000))
    demi = p.bloc("image.rectangle", {"filled": True}, image=(rect, "out"), x=20, y=10, width=10, height=10, color=couleur(p, 0x80FFFFFF))
    p.sortie("image", (demi, "out"))
    chemins = {}
    for nom, chemin in (("png", png), ("bmp", bmp), ("jpg", jpg)):
        w = p.bloc("image.write", image=(demi, "out"), path=chemin, quality=95)
        lue = p.bloc("image.read", path=(w, "out"))
        cmp = p.bloc("image.compare", a=(lue, "out"), b=(demi, "out"))
        p.sortie(nom + " identique", (cmp, "same"))
        p.sortie(nom + " écart max", (cmp, "max"))
        chemins[nom] = lue
    # La copie à l'écriture : une branche change un pixel, l'autre garde le sien.
    change = p.bloc("image.set_pixel", image=(demi, "out"), x=0, y=0, color=couleur(p, 0xFF00FF00))
    avant = p.bloc("image.pixel", image=(demi, "out"), x=0, y=0)
    apres = p.bloc("image.pixel", image=(change, "out"), x=0, y=0)
    p.sortie("avant", (avant, "color"))
    p.sortie("après", (apres, "color"))
    p.sortie("égales", (p.bloc("cmp.eq", x=(demi, "out"), y=(change, "out")), "out"))
    p.sortie("rouge", (p.bloc("image.pixel", image=(chemins["png"], "out"), x=6, y=6), "red"))
    # Les traitements.
    taille = p.bloc("image.size", image=(p.bloc("image.resize", image=(demi, "out"), width=20, height=0), "out"))
    p.sortie("réduite", (taille, "height"))
    p.sortie("pivotée", (p.bloc("image.size", image=(p.bloc("image.rotate", {"angle": 90}, image=(demi, "out")), "out")), "width"))
    p.sortie("recadrée", (p.bloc("image.size", image=(p.bloc("image.crop", image=(demi, "out"), x=35, y=25, width=20, height=20), "out")), "width"))
    seuil = p.bloc("image.threshold", image=(demi, "out"), level=-1)
    p.sortie("seuil", (seuil, "used"))
    p.sortie("histogramme", (p.bloc("image.histogram", {"channel": "red"}, image=(demi, "out")), "counts"))
    p.sortie("couleur", (p.bloc("image.color", red=1, green=2, blue=3, alpha=4), "color"))
    comp = p.bloc("image.color_split", color=0x11223344)
    p.sortie("composante rouge", (comp, "red"))
    # Les tableaux, et retour.
    gris = p.bloc("image.to_gray", image=(demi, "out"))
    p.sortie("gris", (p.bloc("image.size", image=(p.bloc("image.from_gray", gray=(gris, "gray")), "out")), "width"))
    couleurs = p.bloc("image.to_colors", image=(demi, "out"))
    retour = p.bloc("image.from_colors", colors=(couleurs, "colors"))
    p.sortie("aller-retour", (p.bloc("cmp.eq", x=(retour, "out"), y=(demi, "out")), "out"))
    vide = p.bloc("image.size", image=(p.bloc("image.new", width=0, height=0), "out"))
    p.sortie("vide", (vide, "empty"))
    nodes, wires, variables = p.vi()
    d = make_project(str(tmp_path), {"Main": (nodes, wires, variables)})
    lignes, out = lance(d)
    v = valeurs(lignes)
    assert v["image"] == "image 40 × 30", out
    assert v["png identique"] == "true" and v["bmp identique"] == "true" and v["jpg identique"] == "false", out
    assert 0 < int(v["jpg écart max"]) < 160, out
    assert (v["avant"], v["après"], v["égales"]) == (str(0xFF204060), str(0xFF00FF00), "false"), out
    assert v["rouge"] == "255", out
    assert (v["réduite"], v["pivotée"], v["recadrée"]) == ("15", "30", "5"), out
    assert 0 < int(v["seuil"]) < 256, out
    hist = json.loads(v["histogramme"])
    assert len(hist) == 256 and sum(hist) == 1200 and hist[255] == 80 and hist[0x20] == 1200 - 80 - 100, out
    assert v["couleur"] == str(0x04010203) and v["composante rouge"] == "34", out
    assert (v["gris"], v["aller-retour"], v["vide"]) == ("40", "true", "true"), out
    # PIL relit les fichiers.
    lu = pixels(png)
    assert lu[0][0] == (0x20, 0x40, 0x60, 255) and lu[6][6] == (255, 0, 0, 255), lu[6][6]
    assert lu[12][22] == (0x8F, 0x9F, 0xAF, 255) or abs(lu[12][22][0] - 0x90) <= 1, lu[12][22]
    assert pixels(bmp) == lu
    j = pixels(jpg)
    assert max(abs(a - b) for la, lb in zip(j, lu) for pa, pb in zip(la, lb) for a, b in zip(pa[:3], pb[:3])) < 160
    with PILImage.open(png) as im:
        assert im.mode == "RGB" and im.size == (40, 30)
    strict(d)


def test_images_ecrites_par_pil(tmp_path):
    """Des fichiers écrits par PIL — PNG à palette, en gris, RVBA ; BMP 8 et 24 bits ; JPEG classique et progressif —
    se lisent, et le programme les réécrit en PNG : PIL y retrouve les mêmes pixels (de près, pour un JPEG)."""
    base = PILImage.new("RGBA", (23, 17))
    for y in range(17):
        for x in range(23):
            base.putpixel((x, y), (x * 11 % 256, y * 15 % 256, (x * y) % 256, 255 if x < 12 else 128))
    cas = {
        "palette.png": (base.convert("RGB").quantize(20), "PNG", {}),
        "gris.png": (base.convert("L"), "PNG", {}),
        "rvba.png": (base, "PNG", {}),
        "huit.bmp": (base.convert("RGB").quantize(64), "BMP", {}),
        "rvb.bmp": (base.convert("RGB"), "BMP", {}),
        "photo.jpg": (base.convert("RGB"), "JPEG", {"quality": 92}),
        "progressif.jpg": (base.convert("RGB"), "JPEG", {"quality": 92, "progressive": True, "subsampling": 2}),
        "sans extension": (base.convert("RGB"), "PNG", {}),
    }
    p = Plan()
    for nom, (im, fmt, opts) in cas.items():
        im.save(tmp_path / nom, fmt, **opts)
        lue = p.bloc("image.read", path=str(tmp_path / nom))
        p.bloc("image.write", image=(lue, "out"), path=str(tmp_path / ("relu " + nom + ".png")))
    nodes, wires, variables = p.vi()
    d = make_project(str(tmp_path), {"Main": (nodes, wires, variables)})
    lance(d)
    for nom, (im, fmt, _) in cas.items():
        attendu = pixels(tmp_path / nom)
        obtenu = pixels(tmp_path / ("relu " + nom + ".png"))
        assert len(obtenu) == 17 and len(obtenu[0]) == 23, nom
        if fmt == "JPEG":
            ecart = max(abs(a - b) for la, lb in zip(attendu, obtenu) for pa, pb in zip(la, lb) for a, b in zip(pa, pb))
            assert ecart <= 12, (nom, ecart)
        else:
            assert obtenu == attendu, nom


def test_erreurs(tmp_path):
    """Les erreurs d'un bloc Image : −15 (image vide, format inconnu, fichier abîmé, taille impossible, zone ou pixel
    hors de l'image, capture hors de Windows) ; −3 pour le fichier lui-même. Le message dit ce qui ne va pas."""
    (tmp_path / "texte.png").write_text("ceci n'est pas une image", encoding="utf-8")
    (tmp_path / "abime.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 40)
    gif = tmp_path / "anime.gif"
    PILImage.new("RGB", (4, 4)).save(gif, "GIF")
    cas = []

    def un(code, attendu, construit):
        plan = Plan(f"p{len(cas)}_")
        construit(plan)
        cas.append((str(code), attendu, essai(len(cas), plan)))

    absent = tmp_path / "absent.png"
    un(-3, f"impossible de lire le fichier « {absent} » : introuvable", lambda p: p.bloc("image.read", path=str(absent)))
    un(-15, f"l'image « {tmp_path / 'texte.png'} » ne se lit pas : ce n'est pas une image PNG, BMP ou JPEG",
       lambda p: p.bloc("image.read", path=str(tmp_path / "texte.png")))
    un(-15, "ne se lit pas : le PNG est abîmé", lambda p: p.bloc("image.read", path=str(tmp_path / "abime.png")))
    un(-15, "c'est une image GIF, que Filaire ne lit pas encore", lambda p: p.bloc("image.read", path=str(gif)))
    un(-15, "l'extension choisit le format de l'image : .png, .bmp, .jpg ou .jpeg",
       lambda p: p.bloc("image.write", image=(p.bloc("image.new"), "out"), path=str(tmp_path / "x.gif")))
    un(-15, "la qualité d'un JPEG va de 1 à 100 (reçu 0)",
       lambda p: p.bloc("image.write", image=(p.bloc("image.new"), "out"), path=str(tmp_path / "x.jpg"), quality=0))
    un(-3, "impossible d'écrire l'image",
       lambda p: p.bloc("image.write", image=(p.bloc("image.new"), "out"), path=str(tmp_path / "nulle part" / "x.png")))
    un(-15, "l'image est vide : aucun bloc ne l'a encore produite",
       lambda p: p.bloc("image.gray", image=(p.bloc("image.new", width=0, height=0), "out")))
    un(-15, "la taille 0 × 480 ne convient pas à une image", lambda p: p.bloc("image.new", width=0, height=480))
    un(-15, "la taille 70000 × 2 ne convient pas à une image", lambda p: p.bloc("image.new", width=70000, height=2))
    un(-15, "le pixel (40, 0) est hors de l'image de 40 × 30",
       lambda p: p.bloc("image.pixel", image=(p.bloc("image.new", width=40, height=30), "out"), x=40, y=0))
    un(-15, "est hors de l'image de 40 × 30",
       lambda p: p.bloc("image.crop", image=(p.bloc("image.new", width=40, height=30), "out"), x=50, y=0, width=5, height=5))
    un(-15, "les deux images n'ont pas la même taille : 40 × 30 et 30 × 40",
       lambda p: p.bloc("image.compare", a=(p.bloc("image.new", width=40, height=30), "out"), b=(p.bloc("image.new", width=30, height=40), "out")))
    un(-15, "la luminosité et le contraste vont de −100 à 100",
       lambda p: p.bloc("image.brightness_contrast", image=(p.bloc("image.new"), "out"), brightness=150.0))
    un(-15, "le rayon du flou est positif", lambda p: p.bloc("image.blur", image=(p.bloc("image.new"), "out"), radius=-1.0))
    un(-15, "l'épaisseur du trait est d'au moins 1 pixel",
       lambda p: p.bloc("image.line", image=(p.bloc("image.new"), "out"), thickness=0))
    un(-15, "la capture de l'écran ne se fait que sous Windows", lambda p: p.bloc("image.capture_screen"))
    un(-15, "la capture de l'écran ne se fait que sous Windows", lambda p: p.bloc("image.capture_zone"))
    d = make_project(str(tmp_path), {"Main": ([c[2] for c in cas], [])})
    lignes, out = lance(d)
    assert len(lignes) == 2 * len(cas), out
    for k, (code_, debut, _) in enumerate(cas):
        assert lignes[2 * k] == code_ and debut in lignes[2 * k + 1], (k, lignes[2 * k:2 * k + 2], debut)
    strict(d)


# --- une valeur : file d'attente, cluster, variable globale, VI principal -------------------------------------------------------

def test_file_cluster_et_globale(tmp_path):
    """Une image se range dans une file d'attente, dans le champ d'un cluster et dans une variable globale ; elle s'y
    retrouve telle quelle. Une entrée d'image du VI principal part vide ; une sortie s'affiche à la fin."""
    p = Plan()
    im = p.bloc("image.new", width=8, height=6, color=couleur(p, 0xFF112233))
    q = p.bloc("sync.queue_obtain", element=(im, "out"), max=4, name="")
    put = p.bloc("sync.queue_put", queue=(q, "out"), value=(im, "out"), timeout=-1)
    take = p.bloc("sync.queue_take", queue=(put, "out"), timeout=-1)
    p.sortie("de la file", (p.bloc("cmp.eq", x=(take, "value"), y=(im, "out")), "out"))
    cl = p.bloc("bundle", {"type": "Photo", "items": ["i", "nom"]}, i=(im, "out"), nom="essai")
    p.affiche((cl, "out"))
    un = p.bloc("unbundle", {"type": "Photo", "items": ["i"]}, o=(cl, "out"))
    p.sortie("du cluster", (p.bloc("cmp.eq", x=(un, "i"), y=(im, "out")), "out"))
    p.fil((im, "out"), (p.pose(wr(p.suivant(), "g1", 0, 0)), "in"))
    lue = p.pose(rd(p.suivant(), "g1", 0, 0))
    p.sortie("de la globale", (p.bloc("image.size", image=(lue, "out")), "width"))
    p.sortie("entrée", (p.bloc("image.size", image=(p.pose(rd(p.suivant(), "e", 0, 0)), "out")), "empty"))
    nodes, wires, variables = p.vi()
    variables.append(var("e", "photo", "image", "in"))
    types = [{"id": "t1", "kind": "cluster", "name": "Photo", "fields": [{"id": "i", "name": "image", "type": "image"},
                                                                          {"id": "nom", "name": "nom", "type": "string", "default": ""}]}]
    d = types_json(make_project(str(tmp_path), {"Main": (nodes, wires, variables)},
                                globals=[{"id": "g1", "name": "dernière", "type": "image"}]), types)
    lignes, out = lance(d)
    v = valeurs(lignes)
    assert lignes[0] == '{image: image 8 × 6, nom: "essai"}', out
    assert (v["de la file"], v["du cluster"], v["de la globale"], v["entrée"]) == ("true", "true", "8", "true"), out
    assert "#include \"fl_image.h\"" in generated(d, "fl_types.h")
    strict(d)


# --- ce que l'analyse refuse -------------------------------------------------------------------------------------------------

def test_refus(tmp_path):
    """Pas de tableau d'images (« Construire un tableau », un tunnel indexé, « Vider la file ») ; pas d'ordre entre deux
    images ; pas de constante d'image (variable globale, constante de classe) ; pas d'image sur une broche de nombre."""
    p = Plan()
    a = p.bloc("image.new")
    p.bloc("arr.build", e=(a, "out"))
    p.bloc("cmp.gt", x=(a, "out"), y=(a, "out"))
    p.bloc("num.add", x=(a, "out"), y=1)
    q = p.bloc("sync.queue_obtain", element=(a, "out"), max=0, name="")
    p.bloc("sync.queue_flush", queue=(q, "out"))
    nodes, wires, variables = p.vi()
    boucle = struct("l1", "for", 40, 400, 300, 200, tunnels=[("t1", "out", 40, "index")],
                    frames=[frame([node("in1", "image.new", 40, 40)], [wire("lw", ("in1", "out"), ("l1", "t1"))])])
    nodes.append(boucle)
    nodes.append(node("cnt", "const.i32", 0, 400, value=3))
    wires.append(wire("lc", ("cnt", "out"), ("l1", "n")))
    types = [{"id": "t1", "kind": "class", "name": "Caméra", "fields": [{"id": "k", "name": "mire", "type": "image", "const": True}]}]
    d = types_json(make_project(str(tmp_path), {"Main": (nodes, wires, variables)},
                                globals=[{"id": "g1", "name": "fond", "type": "image", "const": True}]), types)
    code, out = cli("check", d)
    assert code != 0, out
    for attendu in ("Une image ne forme pas de tableau : « Construire un tableau » en ferait un tableau d'images.",
                    "« Supérieur ? » ne s'applique pas à des images : elles n'ont pas d'ordre.",
                    "Une image ne forme pas de tableau : « Vider la file » en ferait un tableau d'images.",
                    "Une image ne forme pas de tableau : désactivez l'indexation de ce tunnel de sortie",
                    "La variable globale « fond » ne peut pas être une constante : une image n'a pas de valeur à écrire",
                    "L'attribut « mire » de la classe « Caméra » est une constante : une image n'a pas de valeur à écrire."):
        assert attendu in out, (attendu, out)
    assert "num.add" not in out and ("reçu image" in out or "image" in out), out


# --- les formats --------------------------------------------------------------------------------------------------------------

def test_format_35_et_types_4(tmp_path):
    """Une variable d'image (ou d'une file d'images), ou la broche d'un nœud de code qui en est une, fait un VI au format
    35 ; des blocs Image seuls, non. Un champ d'image fait un fichier de types au format 4. Un VI au format 40 n'est pas
    lu (le 36 est celui de la caméra et de la vidéo, 0.51 ; le 37, celui du son, 0.52 ; le 38, celui du VI générique, 0.55 ; le
    39, celui du dictionnaire, 0.56)."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    with Server(workspace=str(tmp_path)) as srv:
        def lit():
            with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
                return json.load(f)["format"]

        for variables in ([var("v1", "photo", "image")], [var("v1", "file", "queue<image>")]):
            data = {"format": 1, "description": "", "variables": variables, "diagram": {"nodes": [], "wires": []}}
            assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
            assert lit() == 35
        code = node("n1", "code", 0, 0, title="", text="", inputs=[{"id": "i1", "name": "e", "type": "image"}], outputs=[])
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": {"diagram": {"nodes": [code], "wires": []}}})[0] == 200
        assert lit() == 35
        data = {"diagram": {"nodes": [node("n1", "image.new", 0, 0), node("n2", "image.gray", 200, 0)], "wires": [wire(1, ("n1", "out"), ("n2", "image"))]}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": data})[0] == 200
        assert lit() < 35
        types = [{"id": "t1", "kind": "cluster", "name": "Photo", "fields": [{"id": "i", "name": "image", "type": "image"}]}]
        assert srv.post("/api/project/types", {"project": "P", "types": types})[0] == 200
        with open(os.path.join(d, "types.json"), encoding="utf-8") as f:
            assert json.load(f)["format"] == 4
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code_, out = cli("check", d)
    assert "plus récent que cette version de l'outil" in out, out


# --- la visionneuse -------------------------------------------------------------------------------------------------------------

def test_montrer_l_image(tmp_path, monkeypatch):
    """« Montrer l'image » écrit un PNG neuf dans le dossier temporaire, dont le nom commence par le titre (accents
    compris), et le confie à xdg-open, sans l'attendre : ici, un faux xdg-open qui note ce qu'il reçoit. Sans xdg-open,
    l'erreur −15 le dit."""
    faux = tmp_path / "bin"
    faux.mkdir()
    note = tmp_path / "ouvert.txt"
    (faux / "xdg-open").write_text(f"#!/bin/sh\nprintf '%s\\n' \"$1\" >> '{note}'\n", encoding="utf-8")
    os.chmod(faux / "xdg-open", 0o755)
    temp = tmp_path / "temp"
    temp.mkdir()
    p = Plan()
    im = p.bloc("image.new", width=7, height=5, color=couleur(p, 0xFF00FF00))
    for titre in ("Mire n°1", ""):
        p.sortie("fichier " + (titre or "sans titre"), (p.bloc("image.show", image=(im, "out"), title=titre), "path"))
    nodes, wires, variables = p.vi()
    d = make_project(str(tmp_path), {"Main": (nodes, wires, variables)})
    code, out = cli("build", d)
    assert code == 0, out
    exe = os.path.join(d, "build", "bin", "P")
    env = dict(os.environ, PATH=f"{faux}:{os.environ['PATH']}", TMPDIR=str(temp))
    r = subprocess.run([exe], capture_output=True, text=True, timeout=60, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    v = valeurs(r.stdout.splitlines())
    un, deux = v["fichier Mire n°1"], v["fichier sans titre"]
    assert os.path.dirname(un) == str(temp) and os.path.basename(un).startswith("filaire-Mire n°1-") and un.endswith(".png"), un
    assert os.path.basename(deux).startswith("filaire-image-") and un != deux, deux
    for _ in range(50):
        if note.exists() and len(note.read_text(encoding="utf-8").splitlines()) == 2:
            break
        import time
        time.sleep(0.1)
    assert note.read_text(encoding="utf-8").splitlines() == [un, deux]
    assert pixels(un) == [[(0, 255, 0, 255)] * 7] * 5
    # Sans xdg-open : l'erreur le dit, et dit où est l'image.
    vide = tmp_path / "vide"
    vide.mkdir()
    r = subprocess.run([exe], capture_output=True, text=True, timeout=60, env=dict(env, PATH=str(vide)))
    assert r.returncode != 0 and "xdg-open est introuvable" in r.stdout + r.stderr, r.stdout + r.stderr


# --- l'exemple ------------------------------------------------------------------------------------------------------------------

def test_exemple_demoimage(tmp_path):
    """DemoImage : une mire dessinée, traitée, écrite en PNG, en JPEG et en BMP dans le dossier du projet, relue et
    comparée ; sous Windows seulement, une capture de l'écran. Sous Linux, le cas « Windows ? » faux le dit."""
    d = tmp_path / "DemoImage"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoImage"), d)
    code, out = cli("check", str(d))
    assert code == 0 and "aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(str(d))
    v = valeurs(lignes)
    assert v["mire"] == "image 320 × 240", out
    assert v["PNG relu identique"] == "true" and v["BMP relu identique"] == "true", out
    assert float(v["JPEG écart moyen"]) < 3, out
    assert v["capture"] == "sous Windows seulement", out
    for nom in ("mire.png", "mire.jpg", "mire.bmp", "contours.png"):
        assert (d / "sorties" / nom).exists(), nom
    with PILImage.open(d / "sorties" / "mire.png") as im:
        assert im.size == (320, 240)
    strict(str(d))


def test_cmake_du_code_genere(tmp_path):
    """Le CMakeLists.txt généré suffit à compiler l'exemple sans l'outil : les codecs et le transport sont dans ses
    sources, et gdi32, user32 et shell32, sous Windows seulement, dans ses bibliothèques."""
    if not shutil.which("cmake"):
        pytest.skip("cmake absent")
    d = tmp_path / "DemoImage"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoImage"), d)
    code, out = cli("gen", str(d))
    assert code == 0, out
    gen = d / "build" / "gen"
    cmake = (gen / "CMakeLists.txt").read_text(encoding="utf-8")
    assert "image_codecs.cpp" in cmake and "image_transport.cpp" in cmake and "PRIVATE gdi32 user32 shell32" in cmake, cmake
    subprocess.run(["cmake", "-S", str(gen), "-B", str(gen / "out")], check=True, capture_output=True, timeout=300)
    subprocess.run(["cmake", "--build", str(gen / "out")], check=True, capture_output=True, timeout=600)
    r = subprocess.run([str(gen / "out" / "DemoImage")], capture_output=True, text=True, timeout=60, cwd=str(d))
    assert r.returncode == 0 and "capture = sous Windows seulement" in r.stdout, r.stdout + r.stderr
