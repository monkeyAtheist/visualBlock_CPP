"""L'image des programmes générés (0.50), au plus près : les codecs, les traitements, la capture et la visionneuse de
fl::img, sans Filaire autour.

  - zlib (inflate, deflate) contre le zlib de Python : des flux de toutes sortes, dans les deux sens, et abîmés ;
  - le PNG : toutes les sortes (gris de 1 à 16 bits, RVB, palette, gris et RVB avec transparence, en 8 et 16 bits),
    entrelacé ou non, avec tRNS, en plusieurs blocs IDAT, filtres au hasard, écrit par un écrivain en Python et par PIL ;
    écrit par fl::img, relu par PIL à l'identique ;
  - le BMP : de 1 à 32 bits, en-têtes de 12 à 124 octets, de haut en bas ou de bas en haut, masques 555, 565, 4444,
    RLE4 et RLE8 ; écrit par PIL, relu ; écrit par fl::img, relu par PIL à l'identique ;
  - le JPEG : classique et progressif, sous-échantillonnages 4:4:4, 4:2:2, 4:2:0, marqueurs de reprise, gris, CMJN,
    orientations EXIF, comparé à ce que lit PIL (libjpeg) ; écrit par fl::img, relu par PIL, de qualité égale à libjpeg ;
    un en-tête qui annonce plus de pixels que ses données n'en peuvent couvrir, refusé d'emblée (0.51) ;
  - les traitements, contre PIL et numpy : redimensionner (au plus proche, lissé), recadrer, pivoter, retourner, gris,
    seuil (Otsu), luminosité et contraste, flou gaussien (contre celui de PIL), contours (Sobel), négatif, coller
    (contre alpha_composite), histogramme, comparer, dessiner ;
  - des fichiers abîmés au hasard, décodés sous ASan et UBSan, sans rien lire ni écrire hors de leurs tampons ;
  - la compilation sans avertissement par g++ et clang++, et après les macros de <windows.h> ;
  - la branche Windows de image_transport.cpp, compilée et exécutée contre un faux Windows (tests/banc_image_windows.cpp),
    sous Windows 10 et sous Windows 7, et sous ASan et UBSan ; le faux Windows voit qu'on lui retire ce qui compte.

    python3 -m pytest tests/test_image_transport.py
"""
import io
import os
import random
import shutil
import struct
import subprocess
import time
import zlib

import pytest

from harness import ROOT

np = pytest.importorskip("numpy")
PILImage = pytest.importorskip("PIL.Image")
from PIL import Image, ImageFilter, ImageOps  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RESOURCES = os.path.join(ROOT, "resources")
WINSTUB = os.path.join(HERE, "winstub")
CODECS = os.path.join(RESOURCES, "image_codecs.cpp")
TRANSPORT = os.path.join(RESOURCES, "image_transport.cpp")
WARNINGS = ["-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Werror"]

TOOL = None   # le banc compilé, et le dossier de l'essai en cours (la fixture « banc » les règle)
TMP = None
fails = []
count = [0]


def compile_(d, name, sources, *flags, compiler="g++"):
    exe = os.path.join(str(d), name)
    r = subprocess.run([compiler, "-std=c++17", *flags, "-I", RESOURCES, "-o", exe, *sources], capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stderr[:4000]
    return exe


@pytest.fixture(scope="module")
def outil(tmp_path_factory):
    d = tmp_path_factory.mktemp("banc_image")
    return compile_(d, "banc_image", [os.path.join(HERE, "banc_image.cpp"), CODECS], "-O2", *WARNINGS)


@pytest.fixture
def banc(outil, tmp_path):
    """Le banc, et des vérifications qui s'accumulent : l'essai échoue s'il en manque une, et les dit toutes."""
    global TOOL, TMP
    TOOL, TMP = outil, str(tmp_path)
    fails.clear()
    count[0] = 0
    yield
    assert not fails, f"{len(fails)} échecs sur {count[0]} vérifications :\n" + "\n".join(fails[:40])
    assert count[0] > 0


def check(cond, what):
    count[0] += 1
    if not cond:
        fails.append(what)

def run(*args):
    r = subprocess.run([TOOL, *map(str, args)], capture_output=True, timeout=600)
    try:
        r.stdout = r.stdout.decode('utf-8'); r.stderr = r.stderr.decode('utf-8')
    except UnicodeDecodeError:
        check(False, f'message non UTF-8 : {r.stdout!r}')
        r.stdout = r.stdout.decode('utf-8', 'replace'); r.stderr = r.stderr.decode('utf-8', 'replace')
    return r

def raw_write(path, a):
    a = np.ascontiguousarray(a, dtype=np.uint8)
    h, w = a.shape[:2]
    with open(path, 'wb') as f:
        f.write(struct.pack('<ii', w, h))
        f.write(a.tobytes())

def raw_read(path):
    d = open(path, 'rb').read()
    w, h = struct.unpack('<ii', d[:8])
    return np.frombuffer(d[8:], dtype=np.uint8).reshape(h, w, 4).copy()

def decode_file(path):
    out = os.path.join(TMP, 'dec.raw')
    r = run('dec', path, out)
    if r.returncode != 0:
        return None, r.stdout + r.stderr
    return raw_read(out), ''

def decode_bytes(data, name='x.bin'):
    p = os.path.join(TMP, name)
    open(p, 'wb').write(data)
    return decode_file(p)

def pil_rgba(img):
    return np.asarray(img.convert('RGBA'))

rng = np.random.default_rng(1234)

def image_essai(w, h, kind='mix', alpha=False):
    """Une image d'essai : dégradés, carrés, bruit."""
    y, x = np.mgrid[0:h, 0:w]
    r = (x * 255 // max(1, w - 1)).astype(np.uint8)
    g = (y * 255 // max(1, h - 1)).astype(np.uint8)
    b = (((x // 8 + y // 8) % 2) * 200 + 30).astype(np.uint8)
    img = np.stack([r, g, b, np.full((h, w), 255, np.uint8)], axis=-1)
    if kind == 'noise':
        img[..., :3] = rng.integers(0, 256, (h, w, 3), dtype=np.uint8)
    elif kind == 'photo':
        # lisse : sinusoïdes
        img[..., 0] = (127 + 120 * np.sin(x / 7.0) * np.cos(y / 11.0)).astype(np.uint8)
        img[..., 1] = (127 + 120 * np.sin((x + y) / 13.0)).astype(np.uint8)
        img[..., 2] = (127 + 120 * np.cos(x / 17.0 - y / 5.0)).astype(np.uint8)
    if alpha:
        img[..., 3] = ((x + y) * 255 // max(1, w + h - 2)).astype(np.uint8)
    return img

# --- zlib ---
# ---------------------------------------------------------------------------------------------------------------------
def part_zlib():
    samples = {
        'vide': b'', 'un': b'a', 'deux': b'ab', 'trois': b'abc',
        'zeros': bytes(100000), 'aleatoire': rng.integers(0, 256, 70000, dtype=np.uint8).tobytes(),
        'texte': (b'Filaire genere du C++ a partir de diagrammes. ' * 3000),
        'image': image_essai(300, 200, 'mix').tobytes(), 'photo': image_essai(256, 256, 'photo').tobytes(),
        'grand': rng.integers(0, 4, 2_000_000, dtype=np.uint8).tobytes(),
        'longues': (b'x' * 300 + b'y' * 5 + b'x' * 258) * 500,
    }
    for name, data in samples.items():
        src = os.path.join(TMP, 'z.in'); dst = os.path.join(TMP, 'z.out')
        open(src, 'wb').write(data)
        r = run('zc', src, dst)
        check(r.returncode == 0, f'zlib compresse {name}: {r.stdout}')
        comp = open(dst, 'rb').read()
        try:
            back = zlib.decompress(comp)
            check(back == data, f'zlib aller-retour {name}')
        except zlib.error as e:
            check(False, f'zlib.decompress refuse {name}: {e}')
        if len(data) > 1000:
            ratio = len(comp) / len(zlib.compress(data, 6))
            check(ratio < 1.25, f'zlib taux {name} : {ratio:.2f} de celui de zlib niveau 6')
        for level in (0, 1, 6, 9):
            open(src, 'wb').write(zlib.compress(data, level))
            r = run('zd', src, dst, len(data) + 10)
            check(r.returncode == 0 and open(dst, 'rb').read() == data, f'inflate {name} niveau {level}: {r.stdout}')
    # Un flux abîmé est refusé, sans plantage.
    data = zlib.compress(samples['texte'])
    for k in range(200):
        bad = bytearray(data)
        i = random.Random(k).randrange(2, len(bad))
        bad[i] ^= 1 << random.Random(k + 1).randrange(8)
        src = os.path.join(TMP, 'z.in'); open(src, 'wb').write(bytes(bad))
        r = run('zd', src, os.path.join(TMP, 'z.out'), len(samples['texte']) + 10)
        check(r.returncode in (0, 1), f'inflate abîmé {k} : code {r.returncode} {r.stderr[-300:]}')

# ---------------------------------------------------------------------------------------------------------------------
# B. PNG : un écrivain en Python, pour toutes les combinaisons
# ---------------------------------------------------------------------------------------------------------------------
def png_chunk(t, body):
    return struct.pack('>I', len(body)) + t + body + struct.pack('>I', zlib.crc32(t + body) & 0xffffffff)

def pack_row(samples, depth):
    """Une ligne d'échantillons (entiers) à cette profondeur, en octets."""
    if depth == 8:
        return bytes(np.asarray(samples, dtype=np.uint8))
    if depth == 16:
        return np.asarray(samples, dtype='>u2').tobytes()
    out = bytearray()
    acc = 0; nb = 0
    for s in samples:
        acc = (acc << depth) | int(s); nb += depth
        if nb == 8:
            out.append(acc); acc = 0; nb = 0
    if nb:
        out.append(acc << (8 - nb))
    return bytes(out)

def filter_rows(rows, bpp, rnd):
    out = bytearray(); prev = bytes(len(rows[0])) if rows else b''
    for row in rows:
        f = rnd.randrange(5)
        res = bytearray(len(row))
        for i in range(len(row)):
            a = row[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 0: p = 0
            elif f == 1: p = a
            elif f == 2: p = b
            elif f == 3: p = (a + b) >> 1
            else:
                pp = a + b - c; pa = abs(pp - a); pb = abs(pp - b); pc = abs(pp - c)
                p = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
            res[i] = (row[i] - p) & 255
        out.append(f); out += res; prev = row
    return bytes(out)

ADAM7 = [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]

def png_bytes(samples, color, depth, interlace=False, plte=None, trns=None, seed=0, split_idat=False):
    h, w = samples.shape[:2]
    ch = samples.shape[2]
    bpp = max(1, ch * depth // 8)
    rnd = random.Random(seed)
    raw = b''
    passes = ADAM7 if interlace else [(0, 0, 1, 1)]
    for x0, y0, dx, dy in passes:
        sub = samples[y0::dy, x0::dx]
        if sub.shape[0] == 0 or sub.shape[1] == 0:
            continue
        rows = [pack_row(sub[y].reshape(-1), depth) for y in range(sub.shape[0])]
        raw += filter_rows(rows, bpp, rnd)
    out = b'\x89PNG\r\n\x1a\n' + png_chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, depth, color, 0, 0, 1 if interlace else 0))
    if plte is not None:
        out += png_chunk(b'PLTE', bytes(np.asarray(plte, dtype=np.uint8).reshape(-1)))
    if trns is not None:
        out += png_chunk(b'tRNS', trns)
    out += png_chunk(b'tEXt', b'Comment\x00essai')
    comp = zlib.compress(raw, 9)
    if split_idat:
        for i in range(0, len(comp), 37):
            out += png_chunk(b'IDAT', comp[i:i + 37])
    else:
        out += png_chunk(b'IDAT', comp)
    out += png_chunk(b'IEND', b'')
    return out

def scale8(v, depth):
    v = np.asarray(v, dtype=np.int64)
    if depth == 16: return (v >> 8).astype(np.uint8)
    if depth == 8: return v.astype(np.uint8)
    return (v * 255 // ((1 << depth) - 1)).astype(np.uint8)

def part_png_decode():
    sizes = [(1, 1), (3, 2), (7, 5), (17, 13), (33, 9), (64, 40)]
    n = 0
    for (w, h) in sizes:
        for interlace in (False, True):
            for color, depths in ((0, (1, 2, 4, 8, 16)), (2, (8, 16)), (3, (1, 2, 4, 8)), (4, (8, 16)), (6, (8, 16))):
                for depth in depths:
                    n += 1
                    maxv = (1 << depth) - 1
                    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
                    s = rng.integers(0, maxv + 1, (h, w, ch), dtype=np.int64)
                    plte = trns = None
                    ref = np.zeros((h, w, 4), np.uint8)
                    if color == 3:
                        npal = min(1 << depth, 200)
                        s = s % npal
                        plte = rng.integers(0, 256, (npal, 3))
                        alph = rng.integers(0, 256, npal // 2)
                        trns = bytes(np.asarray(alph, dtype=np.uint8))
                        pal = np.concatenate([plte, np.full((npal, 1), 255)], axis=1)
                        pal[:len(alph), 3] = alph
                        ref = pal[s[..., 0]].astype(np.uint8)
                    elif color == 0:
                        g = scale8(s[..., 0], depth)
                        ref[..., 0] = ref[..., 1] = ref[..., 2] = g; ref[..., 3] = 255
                        tv = int(s[0, 0, 0])
                        trns = struct.pack('>H', tv)
                        ref[..., 3][s[..., 0] == tv] = 0
                    elif color == 2:
                        for c in range(3): ref[..., c] = scale8(s[..., c], depth)
                        ref[..., 3] = 255
                        tv = s[0, 0]
                        trns = struct.pack('>HHH', *map(int, tv))
                        ref[..., 3][np.all(s == tv, axis=-1)] = 0
                    elif color == 4:
                        g = scale8(s[..., 0], depth)
                        ref[..., 0] = ref[..., 1] = ref[..., 2] = g; ref[..., 3] = scale8(s[..., 1], depth)
                    else:
                        for c in range(4): ref[..., c] = scale8(s[..., c], depth)
                    data = png_bytes(s, color, depth, interlace, plte, trns, seed=n, split_idat=(n % 3 == 0))
                    got, err = decode_bytes(data, 'p.png')
                    tag = f'PNG {w}x{h} couleur {color} {depth} bits{" entrelacé" if interlace else ""}'
                    check(got is not None, f'{tag} : {err}')
                    if got is not None:
                        check(got.shape == ref.shape and np.array_equal(got, ref), f'{tag} : pixels différents ({np.abs(got.astype(int) - ref).max() if got.shape == ref.shape else got.shape})')
    # Des PNG écrits par PIL
    for mode in ('1', 'L', 'LA', 'P', 'RGB', 'RGBA', 'I;16'):
        base = Image.fromarray(image_essai(45, 31, 'mix', alpha=True), 'RGBA')
        im = base.convert(mode) if mode not in ('P', 'I;16') else (base.convert('RGB').quantize(37) if mode == 'P' else base.convert('L').convert('I;16'))
        buf = io.BytesIO(); im.save(buf, 'PNG'); got, err = decode_bytes(buf.getvalue(), 'pil.png')
        check(got is not None, f'PNG de PIL {mode} : {err}')
        if got is not None:
            ref = pil_rgba(Image.open(io.BytesIO(buf.getvalue()))) if mode != 'I;16' else None
            if mode == 'I;16':
                a = np.asarray(Image.open(io.BytesIO(buf.getvalue()))).astype(np.int64)
                ref = np.stack([(a >> 8)] * 3 + [np.full_like(a, 255)], -1).astype(np.uint8)
            check(np.array_equal(got, ref), f'PNG de PIL {mode} : pixels différents')
    # Abîmés : refusés proprement
    good = png_bytes(rng.integers(0, 256, (20, 20, 3)), 2, 8)
    for k in range(300):
        bad = bytearray(good)
        rr = random.Random(k)
        for _ in range(rr.randrange(1, 4)):
            bad[rr.randrange(len(bad))] = rr.randrange(256)
        if k % 5 == 0: bad = bad[:rr.randrange(len(bad))]
        got, err = decode_bytes(bytes(bad), 'bad.png')
        check(got is not None or err.startswith('ECHEC'), f'PNG abîmé {k} : {err[-200:]}')

def part_png_encode():
    for (w, h) in ((1, 1), (5, 3), (64, 48), (301, 7)):
        for alpha in (False, True):
            for gray in (False, True):
                img = image_essai(w, h, 'noise' if w == 64 else 'mix', alpha)
                if gray: img[..., 1] = img[..., 2] = img[..., 0]
                src = os.path.join(TMP, 'e.raw'); raw_write(src, img)
                dst = os.path.join(TMP, 'e.png')
                r = run('enc', 'png', src, dst)
                check(r.returncode == 0, f'PNG écrit {w}x{h} : {r.stdout}')
                im = Image.open(dst); im.load()
                expect_mode = ('LA' if alpha else 'L') if gray else ('RGBA' if alpha else 'RGB')
                check(im.mode == expect_mode, f'PNG écrit {w}x{h} alpha={alpha} gris={gray} : mode {im.mode}')
                check(np.array_equal(pil_rgba(im), img), f'PNG écrit {w}x{h} alpha={alpha} gris={gray} : pixels')
                got, _ = decode_file(dst)
                check(got is not None and np.array_equal(got, img), f'PNG relu {w}x{h}')
    # Taille d'une capture d'écran typique
    img = image_essai(1280, 720, 'mix'); src = os.path.join(TMP, 'e.raw'); raw_write(src, img)
    import time; t = time.time(); r = run('enc', 'png', src, os.path.join(TMP, 'big.png')); dt = time.time() - t
    pil = io.BytesIO(); Image.fromarray(img).convert('RGB').save(pil, 'PNG')
    mine = os.path.getsize(os.path.join(TMP, 'big.png'))
    check(r.returncode == 0 and mine < 1.5 * len(pil.getvalue()) + 1000, 'PNG 1280x720 : taille raisonnable')

# ---------------------------------------------------------------------------------------------------------------------
# D. BMP
# ---------------------------------------------------------------------------------------------------------------------
def bmp_bytes(pixels_rows_bottom_up, w, h, bpp, header=40, compression=0, palette=None, masks=None, top_down=False, colors_used=0, data=None):
    """Un BMP construit à la main ; data : les octets des pixels déjà rangés (sinon, les lignes données)."""
    if data is None:
        data = b''
        for row in pixels_rows_bottom_up:
            row = bytes(row)
            data += row + bytes((-len(row)) % 4)
    pal = b''
    if palette is not None:
        for (r, g, b) in palette:
            pal += bytes([b, g, r]) + (b'' if header == 12 else b'\x00')
    extra = b''
    if header == 40 and compression in (3, 6):
        extra = b''.join(struct.pack('<I', m) for m in masks[:(4 if compression == 6 else 3)])
    if header == 12:
        hdr = struct.pack('<IHHHH', 12, w, h, 1, bpp)
    else:
        hdr = struct.pack('<IiiHHIIiiII', header, w, -h if top_down else h, 1, bpp, compression, len(data), 2835, 2835, colors_used, 0)
        if header >= 52:
            m = list(masks or [0, 0, 0, 0]) + [0] * 4
            hdr += struct.pack('<III', m[0], m[1], m[2])
        if header >= 56:
            hdr += struct.pack('<I', m[3])
        hdr += bytes(header - len(hdr))
    off = 14 + len(hdr) + len(extra) + len(pal)
    return b'BM' + struct.pack('<IHHI', off + len(data), 0, 0, off) + hdr + extra + pal + data

def part_bmp():
    w, h = 13, 7
    # Palettes 1, 2, 4, 8 bits ; en-têtes 12, 40, 124 ; bas en haut et haut en bas
    for bpp in (1, 2, 4, 8):
        for header in (12, 40, 124):
            for top_down in ((False, True) if header != 12 else (False,)):
                n = 1 << bpp
                pal = [tuple(int(v) for v in rng.integers(0, 256, 3)) for _ in range(n)]
                idx = rng.integers(0, n, (h, w))
                rows = []
                for y in (range(h) if top_down else range(h - 1, -1, -1)):
                    bits = ''.join(format(int(i), f'0{bpp}b') for i in idx[y])
                    bits += '0' * ((-len(bits)) % 8)
                    rows.append(bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)))
                data = bmp_bytes(rows, w, h, bpp, header=header, palette=pal, top_down=top_down)
                ref = np.zeros((h, w, 4), np.uint8)
                for y in range(h):
                    for x in range(w):
                        ref[y, x, :3] = pal[idx[y, x]]; ref[y, x, 3] = 255
                got, err = decode_bytes(data, 'b.bmp')
                tag = f'BMP {bpp} bits en-tête {header}{" haut en bas" if top_down else ""}'
                check(got is not None and np.array_equal(got, ref), f'{tag} : {err}')
    # 24 bits, 32 bits (sans masque : l'octet de transparence), 16 bits 555 et 565, 32 bits à masques avec transparence
    img = image_essai(w, h, 'noise', alpha=True)
    def rows_of(f):
        return [f(img[y]) for y in range(h - 1, -1, -1)]
    got, err = decode_bytes(bmp_bytes(rows_of(lambda r: r[:, [2, 1, 0]].tobytes()), w, h, 24), 'b.bmp')
    ref = img.copy(); ref[..., 3] = 255
    check(got is not None and np.array_equal(got, ref), f'BMP 24 bits : {err}')
    got, err = decode_bytes(bmp_bytes(rows_of(lambda r: r[:, [2, 1, 0, 3]].tobytes()), w, h, 32), 'b.bmp')
    check(got is not None and np.array_equal(got, img), f'BMP 32 bits avec transparence dans l\'octet libre : {err}')
    zero_a = img.copy(); zero_a[..., 3] = 0
    got, err = decode_bytes(bmp_bytes([zero_a[y][:, [2, 1, 0, 3]].tobytes() for y in range(h - 1, -1, -1)], w, h, 32), 'b.bmp')
    check(got is not None and np.array_equal(got, ref), f'BMP 32 bits à octet libre nul : opaque : {err}')
    for name, masks in (('555', (0x7C00, 0x03E0, 0x001F, 0)), ('565', (0xF800, 0x07E0, 0x001F, 0)), ('4444', (0x0F00, 0x00F0, 0x000F, 0xF000))):
        vals = rng.integers(0, 65536, (h, w))
        rows = [struct.pack(f'<{w}H', *map(int, vals[y])) for y in range(h - 1, -1, -1)]
        for header, comp in ((40, 3 if name != '4444' else 6), (56, 3), (108, 3)):
            if name == '555' and header == 40: comp = 0
            data = bmp_bytes(rows, w, h, 16, header=header, compression=comp, masks=masks)
            ref = np.zeros((h, w, 4), np.uint8)
            for c in range(4):
                m = masks[c]
                if not m: ref[..., c] = 255; continue
                sh = (m & -m).bit_length() - 1; nb = bin(m).count('1')
                v = (vals & m) >> sh
                ref[..., c] = ((v * 255 + ((1 << nb) - 1) // 2) // ((1 << nb) - 1)).astype(np.uint8)
            got, err = decode_bytes(data, 'b.bmp')
            check(got is not None and np.array_equal(got, ref), f'BMP 16 bits {name} en-tête {header} : {err} {None if got is None else np.abs(got.astype(int)-ref).max()}')
    data = bmp_bytes(rows_of(lambda r: r[:, [2, 1, 0, 3]].tobytes()), w, h, 32, header=124, compression=3, masks=(0xFF0000, 0xFF00, 0xFF, 0xFF000000))
    got, err = decode_bytes(data, 'b.bmp')
    check(got is not None and np.array_equal(got, img), f'BMP 32 bits V5 à masques : {err}')
    # RLE8 et RLE4 (avec un saut, des fins de ligne, le mode absolu)
    pal = [(i, 255 - i, (i * 7) % 256) for i in range(256)]
    rle8 = bytes([3, 5, 0, 3, 1, 2, 3, 0, 0, 0, 0, 2, 2, 1, 4, 9, 0, 1])
    data = bmp_bytes(None, 8, 3, 8, compression=1, palette=pal, data=rle8)
    ref = np.zeros((3, 8, 4), np.uint8); ref[..., 3] = 255
    def put(x, y, i): ref[2 - y, x, :3] = pal[i]
    for x in range(3): put(x, 0, 5)
    for x, i in zip(range(3, 6), (1, 2, 3)): put(x, 0, i)
    for x in range(2, 6): put(x, 2, 9)
    got, err = decode_bytes(data, 'r8.bmp')
    check(got is not None and np.array_equal(got, ref), f'BMP RLE8 : {err}')
    rle4 = bytes([5, 0x12, 0, 4, 0x34, 0x56, 0, 0, 3, 0x77, 0, 1])
    pal16 = pal[:16]
    data = bmp_bytes(None, 9, 2, 4, compression=2, palette=pal16, data=rle4)
    ref = np.zeros((2, 9, 4), np.uint8); ref[..., 3] = 255
    for x, i in enumerate([1, 2, 1, 2, 1, 3, 4, 5, 6]): ref[1, x, :3] = pal16[i]
    for x in range(3): ref[0, x, :3] = pal16[7]
    got, err = decode_bytes(data, 'r4.bmp')
    check(got is not None and np.array_equal(got, ref), f'BMP RLE4 : {err}')
    # BMP de PIL
    for mode in ('1', 'L', 'P', 'RGB', 'RGBA'):
        base = Image.fromarray(image_essai(37, 23, 'mix', alpha=True), 'RGBA')
        im = base.convert(mode) if mode != 'P' else base.convert('RGB').quantize(50)
        buf = io.BytesIO(); im.save(buf, 'BMP')
        got, err = decode_bytes(buf.getvalue(), 'pil.bmp')
        ref = pil_rgba(im)
        check(got is not None and np.array_equal(got, ref), f'BMP de PIL {mode} : {err}')
    # Écrits par fl::img : relus par PIL
    for alpha in (False, True):
        for (ww, hh) in ((1, 1), (3, 5), (37, 23)):
            img2 = image_essai(ww, hh, 'noise', alpha)
            src = os.path.join(TMP, 'e.raw'); raw_write(src, img2)
            dst = os.path.join(TMP, 'e.bmp'); r = run('enc', 'bmp', src, dst)
            check(r.returncode == 0, f'BMP écrit : {r.stdout}')
            im = Image.open(dst); im.load()
            check(np.array_equal(pil_rgba(im), img2), f'BMP écrit {ww}x{hh} alpha={alpha} relu par PIL ({im.mode})')
            got, _ = decode_file(dst)
            check(got is not None and np.array_equal(got, img2), f'BMP écrit {ww}x{hh} alpha={alpha} relu')
    # Abîmés
    good = bmp_bytes(rows_of(lambda r: r[:, [2, 1, 0]].tobytes()), w, h, 24)
    for k in range(300):
        bad = bytearray(good); rr = random.Random(k)
        for _ in range(rr.randrange(1, 4)): bad[rr.randrange(len(bad))] = rr.randrange(256)
        if k % 4 == 0: bad = bad[:rr.randrange(len(bad))]
        got, err = decode_bytes(bytes(bad), 'bad.bmp')
        check(got is not None or err.startswith('ECHEC'), f'BMP abîmé {k} : {err[-200:]}')

# ---------------------------------------------------------------------------------------------------------------------
# F. JPEG
# ---------------------------------------------------------------------------------------------------------------------
def stats(a, b):
    d = np.abs(a.astype(int) - b.astype(int))
    return d.mean(), d.max()

def psnr(a, b):
    mse = ((a.astype(float) - b.astype(float)) ** 2).mean()
    return 99 if mse == 0 else 10 * np.log10(255 * 255 / mse)

def part_jpeg():
    for (w, h) in ((1, 1), (8, 8), (17, 9), (64, 48), (333, 201)):
        for kind in ('photo', 'mix'):
            base = Image.fromarray(image_essai(w, h, kind)[..., :3], 'RGB')
            for progressive in (False, True):
                for sub in (0, 1, 2):
                    for q in (50, 95):
                        for restart in (0, 3):
                            buf = io.BytesIO()
                            opts = dict(quality=q, subsampling=sub, progressive=progressive)
                            if restart: opts['restart_marker_blocks'] = restart
                            try:
                                base.save(buf, 'JPEG', **opts)
                            except TypeError:
                                opts.pop('restart_marker_blocks'); base.save(buf, 'JPEG', **opts)
                            data = buf.getvalue()
                            got, err = decode_bytes(data, 'j.jpg')
                            ref = pil_rgba(Image.open(io.BytesIO(data)))
                            tag = f'JPEG {w}x{h} {kind} {"progressif" if progressive else "classique"} sous-éch. {sub} q{q} rst{restart}'
                            check(got is not None, f'{tag} : {err}')
                            if got is not None:
                                m, mx = stats(got, ref)
                                check(m < 0.6 and mx <= 12, f'{tag} : écart moyen {m:.3f}, max {mx}')
    # Gris, CMJN, orientation EXIF
    base = Image.fromarray(image_essai(50, 30, 'photo')[..., :3], 'RGB')
    for mode in ('L', 'CMYK'):
        for progressive in (False, True):
            buf = io.BytesIO(); base.convert(mode).save(buf, 'JPEG', quality=90, progressive=progressive)
            got, err = decode_bytes(buf.getvalue(), 'j.jpg')
            ref = pil_rgba(Image.open(io.BytesIO(buf.getvalue())))
            check(got is not None, f'JPEG {mode} : {err}')
            if got is not None:
                m, mx = stats(got, ref)
                check(m < 0.6 and mx <= 12, f'JPEG {mode} progressif={progressive} : écart moyen {m:.3f}, max {mx}')
    for orient in range(1, 9):
        ex = Image.Exif(); ex[0x0112] = orient
        buf = io.BytesIO(); base.save(buf, 'JPEG', quality=92, exif=ex.tobytes())
        got, err = decode_bytes(buf.getvalue(), 'j.jpg')
        ref = pil_rgba(ImageOps.exif_transpose(Image.open(io.BytesIO(buf.getvalue()))))
        check(got is not None and got.shape == ref.shape, f'JPEG orientation {orient} : {err} {None if got is None else got.shape} {ref.shape}')
        if got is not None and got.shape == ref.shape:
            m, mx = stats(got, ref)
            check(m < 0.6 and mx <= 12, f'JPEG orientation {orient} : écart moyen {m:.3f}, max {mx}')
    # Écrits par fl::img
    for (w, h) in ((1, 1), (9, 7), (64, 48), (333, 201)):
        for kind in ('photo', 'mix'):
            img = image_essai(w, h, kind)
            for gray in (False, True):
                if gray: img = img.copy(); img[..., 1] = img[..., 2] = img[..., 0]
                for q in (30, 75, 90, 100):
                    src = os.path.join(TMP, 'e.raw'); raw_write(src, img)
                    dst = os.path.join(TMP, 'e.jpg'); r = run('enc', 'jpg', src, dst, q)
                    tag = f'JPEG écrit {w}x{h} {kind} gris={gray} q{q}'
                    check(r.returncode == 0, f'{tag} : {r.stdout}')
                    im = Image.open(dst); im.load()
                    check(im.mode == ('L' if gray else 'RGB'), f'{tag} : mode {im.mode}')
                    pil = pil_rgba(im)
                    p = psnr(pil[..., :3], img[..., :3])
                    ref = io.BytesIO(); Image.fromarray(img[..., :3]).save(ref, 'JPEG', quality=q, subsampling=0 if q == 100 else 2)
                    pref = psnr(pil_rgba(Image.open(io.BytesIO(ref.getvalue())))[..., :3], img[..., :3])
                    check(p > pref - 1.5 or p > 40, f'{tag} : PSNR {p:.1f} dB contre {pref:.1f} pour libjpeg')
                    got, _ = decode_file(dst)
                    if got is not None:
                        m, mx = stats(got, pil)
                        check(m < 0.6 and mx <= 12, f'{tag} : relu, écart moyen {m:.3f} max {mx}')
    # Abîmés : jamais de plantage
    buf = io.BytesIO(); base.save(buf, 'JPEG', quality=80); good = buf.getvalue()
    buf = io.BytesIO(); base.save(buf, 'JPEG', quality=80, progressive=True); goodp = buf.getvalue()
    for k in range(400):
        src = good if k % 2 else goodp
        bad = bytearray(src); rr = random.Random(k)
        for _ in range(rr.randrange(1, 6)): bad[rr.randrange(len(bad))] = rr.randrange(256)
        if k % 5 == 0: bad = bad[:rr.randrange(len(bad))]
        got, err = decode_bytes(bytes(bad), 'bad.jpg')
        check(got is not None or err.startswith('ECHEC'), f'JPEG abîmé {k} : {err[-300:]}')
    # Un en-tête qui annonce 64861 × 2472 pixels sur quelques centaines d'octets : refusé d'emblée, plutôt que décodé
    # longuement, en zéros (0.51).
    k = good.find(b'\xff\xc0\x00\x11\x08')
    grand = bytearray(good); grand[k + 5:k + 9] = struct.pack('>HH', 2472, 64861)
    debut = time.monotonic()
    got, err = decode_bytes(bytes(grand), 'grand.jpg')
    check(got is None and 'trop peu de données pour une image de 64861 × 2472' in err and time.monotonic() - debut < 5,
          f'JPEG qui annonce trop de pixels : {err[-300:]}')


def op(name, img, *args, extra=None):
    src = os.path.join(TMP, 'o.raw'); raw_write(src, img)
    dst = os.path.join(TMP, 'r.raw')
    if extra is not None:
        e = os.path.join(TMP, 'x.raw'); raw_write(e, extra)
        r = run('op', name, src, dst, e, *args)
    else:
        r = run('op', name, src, dst, *args)
    if r.returncode != 0:
        return None, r.stdout
    try:
        return raw_read(dst), r.stdout
    except Exception:
        return None, r.stdout


def part_traitements():
    img = image_essai(61, 37, 'photo')
    imga = image_essai(61, 37, 'mix', alpha=True)

    # Redimensionner
    for (w, h) in ((30, 18), (122, 74), (61, 10), (200, 37), (7, 90)):
        for smooth in (0, 1):
            got, err = op('resize', img, w, h, smooth)
            ref = np.asarray(Image.fromarray(img).resize((w, h), Image.BILINEAR if smooth else Image.NEAREST, reducing_gap=None)) if smooth == 0 else None
            if smooth == 0:
                check(got is not None and np.array_equal(got, ref), f'redimensionner au plus proche {w}x{h}')
            else:
                # référence exacte : sur chaque axe, la moyenne des pixels couverts (réduction) ou l'interpolation linéaire
                def weights(n_in, n_out):
                    M = np.zeros((n_out, n_in)); s = n_in / n_out
                    for i in range(n_out):
                        if s > 1:
                            a, b = i * s, (i + 1) * s
                            for k in range(int(np.floor(a)), min(n_in, int(np.ceil(b)))):
                                M[i, k] = min(b, k + 1) - max(a, k)
                            M[i] /= M[i].sum()
                        else:
                            c = (i + 0.5) * s - 0.5; f0 = int(np.floor(c)); f = c - f0
                            if f0 < 0: M[i, 0] = 1
                            elif f0 >= n_in - 1: M[i, n_in - 1] = 1
                            else: M[i, f0] = 1 - f; M[i, f0 + 1] = f
                    return M
                Wx = weights(61, w); Wy = weights(37, h)
                ref = np.einsum('yi,ijc,xj->yxc', Wy, img.astype(float), Wx)
                ref = np.clip(np.floor(ref + 0.5), 0, 255)
                m, mx = stats(got, ref)
                check(got is not None and mx <= 1, f'redimensionner lissé {w}x{h} : écart moyen {m:.2f} max {mx}')
                pil = np.asarray(Image.fromarray(img).resize((w, h), Image.BOX if w * h < 61 * 37 else Image.BILINEAR))
                m2, _ = stats(got, pil)
                check(m2 < 3, f'redimensionner lissé {w}x{h} : proche de PIL ({m2:.2f})')
    got, _ = op('resize', img, 30, 0, 1); check(got is not None and got.shape[:2] == (18, 30), f'0 garde les proportions : {None if got is None else got.shape}')
    got, _ = op('resize', img, 0, 74, 0); check(got is not None and got.shape[:2] == (74, 122), 'hauteur seule')
    got, err = op('resize', img, -1, 5, 0); check(got is None and 'négative' in err, f'taille négative : {err}')
    # Recadrer
    got, _ = op('crop', img, 5, 7, 20, 10); check(got is not None and np.array_equal(got, img[7:17, 5:25]), 'recadrer')
    got, _ = op('crop', img, -5, -3, 20, 10); check(got is not None and np.array_equal(got, img[0:7, 0:15]), 'recadrer en partie hors de l\'image')
    got, err = op('crop', img, 100, 100, 5, 5); check(got is None and 'hors' in err, f'recadrer hors : {err}')
    # Pivoter, retourner
    for q in (1, 2, 3):
        got, _ = op('rotate', imga, q); check(got is not None and np.array_equal(got, np.rot90(imga, -q)), f'pivoter {q}')
    got, _ = op('flip', imga, 1); check(got is not None and np.array_equal(got, imga[:, ::-1]), 'retourner horizontal')
    got, _ = op('flip', imga, 0); check(got is not None and np.array_equal(got, imga[::-1]), 'retourner vertical')
    # Niveaux de gris
    got, _ = op('gray', img)
    ref = np.asarray(Image.fromarray(img[..., :3]).convert('L'))
    check(got is not None and np.abs(got[..., 0].astype(int) - ref).max() <= 1 and np.array_equal(got[..., 0], got[..., 1]), 'niveaux de gris')
    # Seuil
    bimodal = np.zeros((40, 40, 4), np.uint8); bimodal[..., 3] = 255
    bimodal[:, :20, :3] = 40 + rng.integers(0, 20, (40, 20, 1)); bimodal[:, 20:, :3] = 190 + rng.integers(0, 20, (40, 20, 1))
    got, out = op('thr', bimodal, -1)
    t = int(out.strip())
    check(60 <= t <= 190 and got is not None and (got[:, :20, 0] == 0).all() and (got[:, 20:, 0] == 255).all(), f'seuil automatique : {t}')
    got, out = op('thr', img, 128)
    lum = np.clip(np.round(0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2]), 0, 255)
    check(got is not None and np.array_equal(got[..., 0] == 255, lum >= 128), 'seuil 128')
    # Luminosité et contraste
    got, _ = op('bc', img, 0, 0); check(got is not None and np.array_equal(got, img), 'luminosité 0 contraste 0 : inchangée')
    got, _ = op('bc', img, 20, 0); check(got is not None and np.abs(got[..., :3].astype(int) - np.clip(img[..., :3].astype(int) + 51, 0, 255)).max() <= 1, 'luminosité +20')
    got, _ = op('bc', img, 0, -100); check(got is not None and (np.abs(got[..., :3].astype(int) - 128) <= 1).all(), 'contraste −100 : gris')
    # Flou : contre le flou gaussien de PIL (même méthode)
    for radius in (0.5, 1, 2.5, 6, 30):
        got, _ = op('blur', img, radius)
        ref = np.asarray(Image.fromarray(img).filter(ImageFilter.GaussianBlur(radius)))
        m, mx = stats(got, ref)
        check(got is not None and m < 0.8 and mx <= 4, f'flou {radius} : écart moyen {m:.2f} max {mx}')
    got, _ = op('blur', img, 0); check(got is not None and np.array_equal(got, img), 'flou 0 : inchangée')
    # Contours : Sobel de la luminance
    got, _ = op('edges', img)
    L = 0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2]
    P = np.pad(L, 1, mode='edge')
    gx = (P[:-2, 2:] + 2 * P[1:-1, 2:] + P[2:, 2:]) - (P[:-2, :-2] + 2 * P[1:-1, :-2] + P[2:, :-2])
    gy = (P[2:, :-2] + 2 * P[2:, 1:-1] + P[2:, 2:]) - (P[:-2, :-2] + 2 * P[:-2, 1:-1] + P[:-2, 2:])
    ref = np.clip(np.floor(np.sqrt(gx * gx + gy * gy) + 0.5), 0, 255)
    check(got is not None and np.abs(got[..., 0].astype(int) - ref).max() <= 1, 'contours (Sobel)')
    # Négatif
    got, _ = op('neg', imga); exp = imga.copy(); exp[..., :3] = 255 - exp[..., :3]
    check(got is not None and np.array_equal(got, exp), 'négatif')
    # Coller (par-dessus, selon la transparence)
    fg = image_essai(20, 15, 'noise', alpha=True)
    got, _ = op('paste', img, 10, -3, extra=fg)
    bg = Image.fromarray(img.copy()); layer = Image.new('RGBA', bg.size, (0, 0, 0, 0)); layer.paste(Image.fromarray(fg), (10, -3))
    ref = np.asarray(Image.alpha_composite(bg, layer))
    m, mx = stats(got, ref)
    check(got is not None and mx <= 2, f'coller : écart max {mx}')
    # Histogramme
    for ch in range(5):
        r = run('op', 'hist', os.path.join(TMP, 'o.raw'), os.path.join(TMP, 'r.raw'), ch)
        raw_write(os.path.join(TMP, 'o.raw'), imga)
        r = run('op', 'hist', os.path.join(TMP, 'o.raw'), os.path.join(TMP, 'r.raw'), ch)
        h = list(map(int, r.stdout.split()))
        if ch == 0:
            lum = np.clip(np.floor(0.299 * imga[..., 0] + 0.587 * imga[..., 1] + 0.114 * imga[..., 2] + 0.5), 0, 255).astype(int)
            ref = np.bincount(lum.reshape(-1), minlength=256)
        else:
            ref = np.bincount(imga[..., ch - 1].reshape(-1), minlength=256)
        check(h == list(ref), f'histogramme {ch}')
    # Comparer
    other = imga.copy(); other[3, 4, 0] ^= 0x10; other[10, 20, 3] = 7
    got, out = op('compare', imga, extra=other)
    mean, mx, px = out.split();
    d = np.abs(imga.astype(int) - other.astype(int))
    check(int(px) == 2 and int(mx) == d.max() and abs(float(mean) - d.mean()) < 1e-6, f'comparer : {out.strip()}')
    got, err = op('compare', imga, extra=img[:10]); check(got is None and 'même taille' in err, f'comparer, tailles différentes : {err}')
    # Rectangle, ligne
    blankimg = np.zeros((20, 30, 4), np.uint8); blankimg[..., 3] = 255
    got, _ = op('rect', blankimg, 2, 3, 10, 6, 1, 1, '0xFFFF0000')
    check(got is not None and (got[3:9, 2:12, 0] == 255).all() and got[..., 0].sum() == 255 * 60, 'rectangle plein')
    got, _ = op('rect', blankimg, 2, 3, 10, 6, 0, 1, '0xFF00FF00')
    check(got is not None and (got[..., 1] == 255).sum() == 2 * 10 + 2 * 4, 'contour de rectangle')
    got, _ = op('line', blankimg, 0, 0, 29, 19, 1, '0xFF0000FF')
    check(got is not None and got[0, 0, 2] == 255 and got[19, 29, 2] == 255 and (got[..., 2] == 255).sum() == 30, 'ligne')
    got, _ = op('line', blankimg, -100, 5, 100, 5, 3, '0x800000FF')
    check(got is not None and (got[4:7, :, 2] > 100).all() and (got[:4, :, 2] == 0).all(), 'ligne épaisse, mi-transparente, débordante')


# =====================================================================================================================
# Les essais
# =====================================================================================================================

def test_zlib(banc):
    part_zlib()


def test_png_lu(banc):
    part_png_decode()


def test_png_ecrit(banc):
    part_png_encode()


def test_bmp(banc):
    part_bmp()


def test_jpeg(banc):
    part_jpeg()


def test_traitements(banc):
    part_traitements()


def graines(d):
    """Des fichiers de toutes les sortes, à abîmer."""
    base = Image.fromarray(image_essai(40, 24, 'photo')[..., :3], 'RGB')
    out = []
    def save(name, data):
        p = os.path.join(str(d), name)
        with open(p, 'wb') as f:
            f.write(data)
        out.append(p)
    for prog in (False, True):
        for sub in (0, 1, 2):
            buf = io.BytesIO()
            base.save(buf, 'JPEG', quality=85, progressive=prog, subsampling=sub, restart_marker_blocks=2)
            save(f'j{int(prog)}{sub}.jpg', buf.getvalue())
    for mode in ('L', 'CMYK'):
        buf = io.BytesIO(); base.convert(mode).save(buf, 'JPEG', quality=85, progressive=True); save(f'j_{mode}.jpg', buf.getvalue())
    ex = Image.Exif(); ex[0x0112] = 6
    buf = io.BytesIO(); base.save(buf, 'JPEG', quality=80, exif=ex.tobytes()); save('j_exif.jpg', buf.getvalue())
    save('p_rgba_i.png', png_bytes(rng.integers(0, 256, (9, 11, 4)), 6, 8, True))
    save('p_rgb16.png', png_bytes(rng.integers(0, 65536, (9, 11, 3)), 2, 16, False))
    save('p_pal4.png', png_bytes(rng.integers(0, 16, (9, 11, 1)), 3, 4, True, plte=rng.integers(0, 256, (16, 3)), trns=b'\x10\x20'))
    save('p_g1.png', png_bytes(rng.integers(0, 2, (9, 11, 1)), 0, 1, False, trns=b'\x00\x01'))
    for mode in ('1', 'P', 'RGB', 'RGBA'):
        im = base.convert(mode) if mode != 'P' else base.quantize(30)
        buf = io.BytesIO(); im.save(buf, 'BMP'); save(f'b_{mode}.bmp', buf.getvalue())
    pal = [(i, 255 - i, (i * 7) % 256) for i in range(256)]
    save('b_rle8.bmp', bmp_bytes(None, 8, 3, 8, compression=1, palette=pal, data=bytes([3, 5, 0, 3, 1, 2, 3, 0, 0, 0, 0, 2, 2, 1, 4, 9, 0, 1])))
    save('b_rle4.bmp', bmp_bytes(None, 9, 2, 4, compression=2, palette=pal[:16], data=bytes([5, 0x12, 0, 4, 0x34, 0x56, 0, 0, 3, 0x77, 0, 1])))
    vals = rng.integers(0, 65536, (5, 7))
    save('b_565.bmp', bmp_bytes([struct.pack('<7H', *map(int, vals[y])) for y in range(5)], 7, 5, 16, header=108, compression=3,
                                masks=(0xF800, 0x07E0, 0x001F, 0)))
    return out


def test_fichiers_abimes_sous_asan(tmp_path):
    """Des fichiers de toutes les sortes, abîmés de mille façons, décodés sous ASan et UBSan : aucun accès hors des
    tampons, aucun comportement indéfini ; chacun se lit, ou se refuse par une Failure."""
    exe = compile_(tmp_path, "fuzz", [os.path.join(HERE, "banc_image_fuzz.cpp"), CODECS], "-O1", "-g", "-fsanitize=address,undefined",
                   "-fno-sanitize-recover=undefined")
    seeds = graines(tmp_path)
    for graine in (1, 2, 3):
        r = subprocess.run([exe, "12000", str(graine), *seeds], capture_output=True, text=True, timeout=1200)
        assert r.returncode == 0 and r.stderr == "", r.stdout[-2000:] + r.stderr[-4000:]
        lus, refuses = (int(x) for x in r.stdout.replace(",", "").split()[0:3:2])
        assert lus > 1000 and refuses > 1000, r.stdout


@pytest.mark.parametrize("compiler", ["g++", "clang++"])
def test_compilation_sans_avertissement(compiler, tmp_path):
    """Les codecs et le transport se compilent sans le moindre avertissement, hors de Windows et (contre les en-têtes
    factices) sous Windows ; et après les macros de <windows.h> (min, max, near, far…)."""
    if not shutil.which(compiler):
        pytest.skip(compiler + " absent")
    for source in (CODECS, TRANSPORT):
        r = subprocess.run([compiler, "-std=c++17", "-O2", *WARNINGS, "-I", RESOURCES, "-c", "-o", os.devnull, source], capture_output=True, text=True,
                           timeout=600)
        assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
    r = subprocess.run([compiler, "-std=c++17", "-fsyntax-only", *WARNINGS, "-D_WIN32=1", "-I", RESOURCES, "-I", WINSTUB, TRANSPORT], capture_output=True,
                       text=True, timeout=600)
    assert r.returncode == 0 and r.stderr == "", r.stderr[:4000]
    avant = tmp_path / "avant.h"
    avant.write_text("".join(f"#include <{h}>\n" for h in ("algorithm", "array", "cmath", "cstdlib", "cstring", "string", "utility", "vector",
                                                             "cstddef", "cstdint", "stdexcept", "memory", "atomic", "chrono", "new", "cerrno")))
    for source in (CODECS, TRANSPORT):
        r = subprocess.run([compiler, "-std=c++17", "-fsyntax-only", "-I", RESOURCES, "-include", str(avant), "-include",
                            os.path.join(WINSTUB, "macros_hostiles.h"), source], capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr[:4000]


# --- la branche Windows, contre un faux Windows ------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def banc_windows(tmp_path_factory):
    d = tmp_path_factory.mktemp("banc_image_windows")
    return compile_(d, "banc_windows", [os.path.join(HERE, "banc_image_windows.cpp"), CODECS], "-O1", "-g", "-Wall", "-Wextra", "-Wpedantic",
                    "-Wshadow", "-Werror", "-I", WINSTUB)


@pytest.mark.parametrize("ancien", [False, True])
@pytest.mark.parametrize("partie,au_moins", [("ecran", 12), ("zone", 10), ("fenetres", 20), ("visionneuse", 8)])
def test_branche_windows(banc_windows, partie, au_moins, ancien):
    """La branche Windows de image_transport.cpp, exécutée, partie par partie, sous Windows 10 et sous Windows 7 :
      - ecran : l'écran principal et le bureau entier (deux écrans, le second à gauche), en vrais pixels malgré l'échelle
        de 125 %, la transparence opaque, les fenêtres en couches comprises (CAPTUREBLT) ;
      - zone : à cheval sur le bord du bureau (noir au-dehors), vide, trop grande, la mémoire graphique qui manque ;
      - fenetres : une fenêtre recouverte capturée entière, sans ses bordures invisibles (dwmapi ; Windows 7 n'en a pas) ;
        une fenêtre de la carte graphique (PW_RENDERFULLCONTENT, que Windows 7 ignore) ; une qui ne sait pas se dessiner
        ailleurs (ce que l'écran en montre) ; réduite, fermée ;
      - visionneuse : le chemin en UTF-16, accents compris ; COM ouvert et refermé sur le fil, ou laissé tel qu'il était ;
        l'échec dit par GetLastError (pas d'association, annulé, autre).
    Et la discipline : tout contexte et toute image rendus, rien de détruit encore choisi, l'image hors de son contexte
    pour GetDIBits, les bibliothèques par le chemin du système."""
    r = subprocess.run([banc_windows, partie, *(["ancien"] if ancien else [])], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    n = int(r.stdout.split("(")[1].split()[0])
    assert n >= au_moins, r.stdout


def test_branche_windows_sous_asan(tmp_path):
    exe = compile_(tmp_path, "banc_san", [os.path.join(HERE, "banc_image_windows.cpp"), CODECS], "-O1", "-g", "-fsanitize=address,undefined",
                   "-fno-sanitize-recover=undefined", "-I", WINSTUB)
    for args in ([], ["tout", "ancien"]):
        r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0 and r.stderr == "", r.stdout + r.stderr


@pytest.mark.parametrize("avant,apres,attendu", [
    # GetDIBits, l'image encore choisie dans son contexte : Windows refuse.
    ("        if (old_) {\n            SelectObject(dc_, old_);\n            old_ = nullptr;\n        }\n        BITMAPINFO info;",
     "        BITMAPINFO info;", "GetDIBits d'une image encore choisie"),
    # Sans CAPTUREBLT, les fenêtres en couches manqueraient à la capture.
    ("SRCCOPY | CAPTUREBLT))\n        fail(\"Windows a refusé la capture de l'écran", "SRCCOPY))\n        fail(\"Windows a refusé la capture de l'écran",
     "(g_bltFlags & CAPTUREBLT) != 0"),
    # Sans l'attention à l'échelle, l'écran mesuré serait réduit.
    ("Raster captureScreen(bool allScreens)\n{\n    dpiAware();", "Raster captureScreen(bool allScreens)\n{", "échec ligne"),
    # COM jamais refermé.
    ("    if (com >= 0 && uninit) uninit();\n", "", "échec ligne"),
])
def test_le_faux_windows_voit_ce_qu_on_lui_retire(tmp_path, avant, apres, attendu):
    """Le banc n'est pas complaisant : sans ce qui compte, il échoue."""
    source = open(TRANSPORT, encoding="utf-8").read()
    assert source.count(avant) == 1, avant
    (tmp_path / "image_transport.h").write_text(open(os.path.join(RESOURCES, "image_transport.h"), encoding="utf-8").read(), encoding="utf-8")
    (tmp_path / "image_transport.cpp").write_text(source.replace(avant, apres), encoding="utf-8")
    banc = (tmp_path / "banc.cpp")
    banc.write_text(open(os.path.join(HERE, "banc_image_windows.cpp"), encoding="utf-8").read(), encoding="utf-8")
    r = subprocess.run(["g++", "-std=c++17", "-O1", "-I", str(tmp_path), "-I", RESOURCES, "-I", WINSTUB, "-o", str(tmp_path / "banc"), str(banc), CODECS],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[:3000]
    r = subprocess.run([str(tmp_path / "banc")], capture_output=True, text=True, timeout=300)
    assert r.returncode != 0 and attendu in r.stdout, r.stdout
