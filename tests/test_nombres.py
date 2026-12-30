"""Nombres (0.39) : les entiers de 8 à 64 bits, signés ou non, et le flottant simple, à côté de i32 et de f64.
Le type commun de deux nombres, les calculs de chaque type et leur débordement, les conversions, d'office sur
un fil ou par un bloc, les blocs de bits sur tous les entiers, les constantes typées, les valeurs initiales, la
ligne de commande, les tableaux, les boucles, les sous-VI, les fichiers INI et JSON, le format 26 des VI ; et le
banc de la bibliothèque d'exécution (tests/banc_nombres.cpp), dont chaque résultat est recalculé ici.

    python3 -m pytest tests/test_nombres.py
"""
import json
import os
import re
import struct as binaire
import subprocess

import pytest

from harness import ROOT, Server
from runtime_bench import compile_bench
from test_arrays import strict
from test_core import check, cli, make_project, node, wire
from test_structures import generated, struct
from test_variables import rd, var, wr
from test_web import Plan, lance, valeurs

ENTIERS = {"i8": (8, True), "u8": (8, False), "i16": (16, True), "u16": (16, False), "i32": (32, True), "u32": (32, False),
           "i64": (64, True), "u64": (64, False)}
TYPES = list(ENTIERS) + ["f32", "f64"]
CPP = {"i8": "int8_t", "u8": "uint8_t", "i16": "int16_t", "u16": "uint16_t", "i32": "int32_t", "u32": "uint32_t", "i64": "int64_t",
       "u64": "uint64_t", "f32": "float", "f64": "double"}
SIGLE = {"i8": "I8", "u8": "U8", "i16": "I16", "u16": "U16", "i32": "I32", "u32": "U32", "i64": "I64", "u64": "U64", "f32": "SGL", "f64": "DBL"}


# --- les mêmes calculs, en Python, sur des entiers sans limite -------------------------------------------------

def largeur(t):
    return ENTIERS[t][0]


def signe(t):
    return ENTIERS[t][1]


def motif(t, x):
    return x & ((1 << largeur(t)) - 1)


def boucle(t, v):
    """Ce qu'un entier de ce type garde d'une valeur : ses bits de poids faible."""
    w, s = ENTIERS[t]
    v &= (1 << w) - 1
    return v - (1 << w) if s and v >> (w - 1) else v


def bornes(t):
    w, s = ENTIERS[t]
    return (-(1 << (w - 1)), (1 << (w - 1)) - 1) if s else (0, (1 << w) - 1)


def commun(a, b):
    """Le type commun de deux nombres : le double, sinon le flottant simple, sinon le plus petit entier qui
    contient l'un et l'autre ; u64 l'emporte sur tout entier signé, faute de plus large."""
    if a == b:
        return a
    if "f64" in (a, b):
        return "f64"
    if "f32" in (a, b):
        return "f32"
    (wa, sa), (wb, sb) = ENTIERS[a], ENTIERS[b]
    if sa == sb:
        return a if wa >= wb else b
    (ws, s), (wu, u) = ((wa, a), (wb, b)) if sa else ((wb, b), (wa, a))
    if ws > wu:
        return s
    return {8: "i16", 16: "i32", 32: "i64", 64: "u64"}[wu]


def arrondi(t, d):
    """Un flottant devenu entier : au plus proche, pair en cas d'égalité, borné, NaN vaut 0."""
    if d != d:
        return 0
    lo, hi = bornes(t)
    r = d if d in (float("inf"), float("-inf")) else round(d)
    limite = 2 ** (largeur(t) - 1 if signe(t) else largeur(t))
    if r >= limite:
        return hi
    if signe(t):
        if r <= -limite:
            return lo
    elif r <= 0:
        return 0
    return int(r)


def shl(t, x, n):
    w = largeur(t)
    if n <= -w or n >= w:
        return 0
    return boucle(t, motif(t, x) << n if n >= 0 else motif(t, x) >> -n)


def shr(t, x, n, garde):
    w = largeur(t)
    if n < 0:
        return 0 if n <= -w else shl(t, x, -n)
    if n == 0:
        return x
    plein = garde and signe(t) and x < 0
    if n >= w:
        return -1 if plein else 0
    u = motif(t, x) >> n
    if plein:
        u |= ((1 << w) - 1) ^ ((1 << (w - n)) - 1)
    return boucle(t, u)


def rot(t, x, n):
    w = largeur(t)
    k = n % w
    return x if k == 0 else boucle(t, (motif(t, x) << k) | (motif(t, x) >> (w - k)))


def bas(width):
    return 0 if width <= 0 else (1 << min(width, 64)) - 1


def champ(t, x, pos, width):
    if pos < 0 or pos >= largeur(t):
        return 0
    return boucle(t, (motif(t, x) >> pos) & bas(width))


def loge(t, x, valeur, pos, width):
    if pos < 0 or pos >= largeur(t) or width <= 0:
        return x
    tout = (1 << 64) - 1
    masque = (bas(width) << pos) & tout
    return boucle(t, (motif(t, x) & ~masque) | (((valeur & tout) << pos) & masque))


def bit(t, x, pos):
    return 0 <= pos < largeur(t) and (motif(t, x) >> pos) & 1 == 1


def mis(t, x, pos, on):
    if not 0 <= pos < largeur(t):
        return x
    return boucle(t, motif(t, x) | (1 << pos)) if on else boucle(t, motif(t, x) & ~(1 << pos))


def bascule(t, x, pos):
    return x if not 0 <= pos < largeur(t) else boucle(t, motif(t, x) ^ (1 << pos))


def uns(t, x):
    return bin(motif(t, x)).count("1")


def quotient(t, x, y):
    return 0 if y == 0 else boucle(t, x // y)


def reste(t, x, y):
    return x if y == 0 else x % y


def borne(x, lo, hi):
    if hi < lo:
        lo, hi = hi, lo
    return lo if x < lo else hi if hi < x else x


def montre(t, x, base):
    """Un entier affiché dans une base : un nombre pair de chiffres en hexadécimal, des groupes de quatre en binaire."""
    if base == 10:
        return str(x)
    chiffres = format(motif(t, x), "X" if base == 16 else "b")
    pas = 2 if base == 16 else 4
    chiffres = "0" * (-len(chiffres) % pas) + chiffres
    return "0x" + chiffres if base == 16 else "0b" + "_".join(chiffres[i:i + 4] for i in range(0, len(chiffres), 4))


def lit(t, texte):
    """Un entier lu comme flrt::parse_int le lit ; None s'il ne convient pas."""
    s = texte.strip(" \t\r\n")
    negatif = ecrit = False
    if s[:1] in ("+", "-"):
        ecrit, negatif, s = True, s[0] == "-", s[1:]
    base = 10
    if len(s) > 2 and s[0] == "0" and s[1] in "xX":
        base, s = 16, s[2:]
    elif len(s) > 2 and s[0] == "0" and s[1] in "bB":
        base, s = 2, s[2:]
    valeur, chiffre, separe = 0, False, False
    for c in s:
        if c == "_":
            if not chiffre:
                return None
            chiffre, separe = False, True
            continue
        d = int(c, 36) if c.isascii() and c.isalnum() else 99
        if d >= base:
            return None
        valeur = valeur * base + d
        if valeur > (1 << 64) - 1:
            return None
        chiffre, separe = True, False
    if not chiffre or separe:
        return None
    tout = (1 << largeur(t)) - 1
    if valeur > tout:
        return None
    if base == 10 or ecrit:
        if signe(t):
            haut = tout >> 1
            if valeur > (haut + 1 if negatif else haut):
                return None
            return -valeur if negatif else valeur
        return None if negatif and valeur else valeur
    return boucle(t, valeur)


def f32(v):
    """La valeur d'un flottant simple : le double le plus proche qu'il sait porter."""
    return binaire.unpack("f", binaire.pack("f", v))[0]


def texte(t, v):
    """Un nombre comme le programme l'affiche."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if t == "f64":
        return "%.15g" % v
    if t == "f32":
        return "%.7g" % f32(v)
    return str(v)


def ecrit(t, v):
    """La valeur telle qu'un fichier la garde : un entier de 64 bits au-delà de 2^53 s'écrit en chaîne."""
    return str(v) if t in ENTIERS and abs(v) > 2 ** 53 else v


def entree(p, nom, typ, defaut=None, portee="in"):
    """Une variable d'entrée du VI, et la sortie du nœud qui la lit."""
    p.variables.append(var(nom, nom, typ, portee, defaut))
    return (p.pose(rd(p.suivant(), nom, 0, 0)), "out")


def constante(p, typ, valeur, **props):
    """Une constante de ce type : « Constante entière » ou « Constante numérique », qui dit son type."""
    bloc = "const.f64" if typ in ("f32", "f64") else "const.i32"
    return (p.pose(node(p.suivant(), bloc, 0, 0, value=ecrit(typ, valeur), type=typ, **props)), "out")


def ecrite(p, nom, typ, source):
    """Une sortie du VI d'un type déclaré : ce qui y arrive est converti d'office."""
    p.variables.append(var(nom, nom, typ, "out"))
    p.fil(source, (p.pose(wr(p.suivant(), nom, 0, 0)), "in"))


# --- le banc de la bibliothèque d'exécution --------------------------------------------------------------------------

DECALAGES = [-200, -65, -64, -63, -33, -32, -31, -17, -16, -9, -8, -7, -1, 0, 1, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 200]
DOUBLES = [0.5, 1.5, 2.5, -0.5, -1.5, -2.5, 300.7, -300.7, 1e10, -1e10, 1e19, -1e19, 1.8e19, 2e19, 9.3e18, -9.3e18, 127.5, 128.5, 255.5, 256.5,
           32767.5, 65535.5, 65536.5, 2147483647.5, 4294967295.5, 0.0, -0.0, 1e300, -1e300, float("nan"), float("inf"), float("-inf")]
FLOATS = [0.5, 1.5, 2.5, -2.5, 300.75, -300.75, 1e10, -1e10, 3e19, -3e19, 127.5, 255.5, 65535.5]
LARGES = [0, 1, -1, 127, 128, 255, 256, -128, -129, 32767, 32768, 65535, 65536, 2147483647, 2147483648, -2147483648, 4294967295, 4294967296,
          9223372036854775807, -9223372036854775808]
TEXTES = ["0", "1", "-1", "127", "128", "255", "256", "-128", "-129", "65535", "65536", "0xFF", "0x100", "0xFFFF", "0x1_0000", "0xFFFFFFFF",
          "0x1_0000_0000", "0xFFFF_FFFF_FFFF_FFFF", "0x1_0000_0000_0000_0000", "-0x80", "+0x7F", "0b1111_1111", "0b1_0000_0000", " 42 ", "4_2",
          "42_", "", "-", "0x", "1.5", "18446744073709551615", "18446744073709551616", "9223372036854775807", "9223372036854775808",
          "-9223372036854775808", "-9223372036854775809"]


def echantillons(t):
    lo, hi = bornes(t)
    v = [0, 1, 2, 3, 7, 100, hi, lo, hi - 1, hi // 3]
    return v + [-1, -2, -100, lo + 1] if signe(t) else v


def lignes_du_banc(t):
    """Les lignes que le banc écrit pour ce type, recalculées."""
    xs = echantillons(t)
    out = []

    def rang(nom, f):
        out.append(f"{t} {nom}: " + " ".join(str(int(v)) if isinstance(v, bool) else str(v) for v in map(f, xs)))

    for n in DECALAGES:
        rang(f"shl({n})", lambda x: shl(t, x, n))
        rang(f"shr_signe({n})", lambda x: shr(t, x, n, True))
        rang(f"shr_zeros({n})", lambda x: shr(t, x, n, False))
        rang(f"rot({n})", lambda x: rot(t, x, n))
        rang(f"champ3({n})", lambda x: champ(t, x, n, 3))
        rang(f"champ70({n})", lambda x: champ(t, x, n, 70))
        rang(f"loge5({n})", lambda x: loge(t, x, -11, n, 5))
        rang(f"loge40({n})", lambda x: loge(t, x, 0xF0F0F0F0F0, n, 40))
        rang(f"bit({n})", lambda x: bit(t, x, n))
        rang(f"mis({n})", lambda x: mis(t, x, n, True))
        rang(f"ote({n})", lambda x: mis(t, x, n, False))
        rang(f"bascule({n})", lambda x: bascule(t, x, n))
    rang("uns", lambda x: uns(t, x))
    rang("signe", lambda x: (x > 0) - (x < 0))
    rang("hex", lambda x: montre(t, x, 16))
    rang("bin", lambda x: montre(t, x, 2))
    rang("dec", lambda x: montre(t, x, 10))
    for y in xs:
        rang(f"quotient({y})", lambda x: quotient(t, x, y))
        rang(f"reste({y})", lambda x: reste(t, x, y))
        rang(f"borne({y})", lambda x: borne(x, y, 100))
    out.append(f"{t} de_double: " + " ".join(str(arrondi(t, d)) for d in DOUBLES))
    out.append(f"{t} de_float: " + " ".join(str(arrondi(t, f32(d))) for d in FLOATS))
    out.append(f"{t} d_entier: " + " ".join(str(boucle(t, v)) for v in LARGES))
    out.append(f"{t} lu: " + " ".join("-" if lit(t, s) is None else str(lit(t, s)) for s in TEXTES))
    out.append(f"{t} tableau: [{', '.join(map(str, xs))}] somme={boucle(t, sum(xs))} max={xs.index(max(xs))} min={xs.index(min(xs))}")
    out.append(f"{t} converti: [{', '.join(str(arrondi(t, d)) for d in (1.4, 2.5, 3.5, -7.6, 1e30))}]")
    return out


def test_banc_des_nombres(tmp_path):
    """La bibliothèque d'exécution, pour chaque type d'entier : décalages, rotations, champs de bits, quotients,
    conversions, lecture et écriture dans une base. Chaque résultat est recalculé en Python."""
    with open(os.path.join(ROOT, "tests", "banc_nombres.cpp"), encoding="utf-8") as f:
        exe = compile_bench(tmp_path, f.read(), "banc_nombres")
    r = subprocess.run([str(exe), "--voie=0xFF", "--grand=-9223372036854775808", "--gain=0.1", "--t=-1,0x7FFF", "--g=0.1,2"],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    recu = r.stdout.splitlines()
    attendu = [ligne for t in ENTIERS for ligne in lignes_du_banc(t)]
    for k, ligne in enumerate(attendu):
        assert recu[k] == ligne, f"ligne {k + 1} :\n  reçu    {recu[k][:300]}\n  attendu {ligne[:300]}"
    assert recu[len(attendu):] == [
        "f32 texte: 0.1 0.3333333 1.677722e+07 -2.5 [0.1, 2]",
        "to_i32: 2 2 5 -2147483648 -1 200",
        "enum_key: 200 -3 4000000000 Marche",
        "voie = 255", "grand = -9223372036854775808", "gain = 0.1", "t = [-1, 32767]", "g = [0.1, 2]", "voie = 0xFF",
        "t = [0b1111_1111_1111_1111, 0b0111_1111_1111_1111]"]
    # Une valeur qui ne tient pas dans le type de l'entrée est refusée, avec le type attendu.
    for arg, why in (("--voie=256", "--voie=256 : entier 8 bits sans signe attendu"), ("--grand=9223372036854775808", "entier 64 bits attendu"),
                     ("--t=1,40000", "--t=40000 : entier 16 bits attendu"), ("--gain=deux", "--gain=deux : nombre attendu")):
        r = subprocess.run([str(exe), arg], capture_output=True, text=True, timeout=120)
        assert r.returncode == 2 and why in r.stderr, (arg, r.stderr)


# --- le type commun -----------------------------------------------------------------------------------------------------

def test_le_type_commun_de_deux_nombres(tmp_path):
    """Deux nombres de types différents dans un calcul : le résultat prend le plus grand ; un signé avec un non
    signé au moins aussi large donne le signé juste au-dessus ; seul u64 l'emporte sur un signé."""
    assert [commun(a, b) for a, b in (("u8", "i8"), ("u16", "i8"), ("u8", "i16"), ("u32", "i32"), ("u32", "i8"), ("u8", "i32"), ("u64", "i8"),
                                      ("u64", "i64"), ("u8", "u16"), ("i16", "i64"), ("i64", "f32"), ("i32", "f64"), ("f32", "f64"), ("u8", "f32"))] == \
        ["i16", "i32", "i16", "i64", "i64", "i32", "u64", "u64", "u16", "i64", "f32", "f64", "f64", "f32"]
    p = Plan()
    sources = {t: entree(p, "e_" + t, t, 1) for t in TYPES}
    attendu = {}
    for a in TYPES:
        for b in TYPES:
            nid = p.bloc("num.add", x=sources[a], y=sources[b])
            attendu[nid] = commun(a, b)
            p.sortie(f"s_{a}_{b}", (nid, "out"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    code, out = cli("gen", d)
    assert code == 0, out
    cpp = generated(d)
    for nid, t in attendu.items():
        assert re.search(rf"const {CPP[t]} add_{nid} = ", cpp), (nid, t)
    # Une entrée d'un autre type que le résultat y est convertie ; le résultat d'un entier étroit revient à son type.
    assert "const int16_t add_" in cpp and "static_cast<int16_t>(static_cast<int16_t>(e_i8) + static_cast<int16_t>(e_u8))" in cpp
    assert "= static_cast<uint8_t>(e_u8 + e_u8);" in cpp and "= e_u32 + e_u32;" in cpp and "= e_f32 + e_f32;" in cpp
    assert "= static_cast<int64_t>(e_i32) + static_cast<int64_t>(e_u32);" in cpp
    # La sortie du VI, laissée automatique, a pris le type du résultat.
    assert "int16_t& s_i8_u8" in generated(d, "vi_Main.h") and "uint64_t& s_u64_i8" in generated(d, "vi_Main.h")
    strict(d)


# --- les calculs de chaque type ---------------------------------------------------------------------------------------------

VALEURS = {"i8": (100, 50), "u8": (200, 100), "i16": (30000, 10000), "u16": (60000, 10000), "i32": (2000000000, 1000000000),
           "u32": (4000000000, 1000000000), "i64": (9000000000000000000, 1000000000000000000),
           "u64": (18000000000000000000, 1000000000000000000), "f32": (1.5, 0.25), "f64": (1.5, 0.25)}


def calculs(t, x, y, n):
    """Ce que le VI des calculs doit afficher pour ces entrées."""
    if t in ENTIERS:
        b = lambda v: boucle(t, v)
        r = {"add": b(x + y), "sub": b(x - y), "mul": b(x * y), "quot": quotient(t, x, y), "rem": reste(t, x, y), "inc": b(x + 1), "dec": b(x - 1),
             "neg": b(-x), "abs": b(abs(x)), "sign": (x > 0) - (x < 0), "square": b(x * x), "max": max(x, y), "min": min(x, y), "clamp": y,
             "lt": x < y, "eq": x == y, "somme": b(x + y + x), "texte": x,
             "and": b(motif(t, x) & motif(t, y)), "or": b(motif(t, x) | motif(t, y)), "xor": b(motif(t, x) ^ motif(t, y)), "not": b(~x),
             "shl": shl(t, x, n), "shr": shr(t, x, n, True), "shr0": shr(t, x, n, False), "rot": rot(t, x, n), "test": bit(t, x, n),
             "set": mis(t, x, n, True), "toggle": bascule(t, x, n), "count": uns(t, x), "field": champ(t, x, n, 4), "setfield": loge(t, x, y, n, 4)}
        return {k: texte("i32" if k == "count" else t, v) for k, v in r.items()}
    q = float(x // y)
    r = {"add": x + y, "sub": x - y, "mul": x * y, "quot": q, "rem": x - y * q, "inc": x + 1, "dec": x - 1, "neg": -x, "abs": abs(x),
         "sign": float((x > 0) - (x < 0)), "square": x * x, "max": max(x, y), "min": min(x, y), "clamp": y, "lt": x < y, "eq": x == y, "somme": x + y + x,
         "texte": x}
    return {k: texte(t, v) for k, v in r.items()}


@pytest.mark.parametrize("t", TYPES)
def test_les_calculs_de_chaque_type(tmp_path, t):
    """Les blocs numériques et les blocs de bits, pour chaque type : le résultat garde le type des entrées, et un
    débordement reboucle (200 + 100 donne 44 sur 8 bits sans signe). Les mêmes, relancés d'autres valeurs."""
    x, y = VALEURS[t]
    p = Plan()
    X, Y, N = entree(p, "x", t, ecrit(t, x)), entree(p, "y", t, ecrit(t, y)), entree(p, "n", "i32", 3)
    for nom, bloc in (("add", "num.add"), ("sub", "num.sub"), ("mul", "num.mul"), ("max", None), ("lt", "cmp.lt")):
        if bloc:
            p.sortie(nom, (p.bloc(bloc, x=X, y=Y), "out"))
    q = p.bloc("num.quotrem", x=X, y=Y)
    p.sortie("quot", (q, "q"))
    p.sortie("rem", (q, "r"))
    for nom in ("inc", "dec", "neg", "abs", "sign", "square"):
        p.sortie(nom, (p.bloc("num." + nom, x=X), "out"))
    m = p.bloc("num.minmax", x=X, y=Y)
    p.sortie("max", (m, "max"))
    p.sortie("min", (m, "min"))
    p.sortie("clamp", (p.bloc("num.clamp", x=X, lo=Y, hi=Y), "out"))
    p.sortie("eq", (p.bloc("cmp.eq", x=X, y=Y), "out"))
    tableau = p.bloc("arr.build", {"repeat": 3}, e=X, e2=Y, e3=X)
    p.sortie("somme", (p.bloc("arr.sum", a=(tableau, "out")), "out"))
    p.sortie("texte", (p.bloc("str.from_num", x=X), "out"))
    if t in ENTIERS:
        for nom in ("and", "or", "xor"):
            p.sortie(nom, (p.bloc("bits." + nom, x=X, y=Y), "out"))
        p.sortie("not", (p.bloc("bits.not", x=X), "out"))
        p.sortie("shl", (p.bloc("bits.shl", x=X, n=N), "out"))
        p.sortie("shr", (p.bloc("bits.shr", x=X, n=N, signe=True), "out"))
        p.sortie("shr0", (p.bloc("bits.shr", x=X, n=N, signe=False), "out"))
        p.sortie("rot", (p.bloc("bits.rotate", x=X, n=N), "out"))
        p.sortie("test", (p.bloc("bits.test", x=X, pos=N), "out"))
        p.sortie("set", (p.bloc("bits.set", x=X, pos=N, on=True), "out"))
        p.sortie("toggle", (p.bloc("bits.toggle", x=X, pos=N), "out"))
        p.sortie("count", (p.bloc("bits.count", x=X), "out"))
        p.sortie("field", (p.bloc("bits.field", x=X, pos=N, width=4), "out"))
        p.sortie("setfield", (p.bloc("bits.set_field", x=X, v=Y, pos=N, width=4), "out"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    lignes, out = lance(d)
    assert " -fwrapv " in out   # un entier signé qui déborde reboucle : g++ et clang++ en reçoivent l'ordre
    assert valeurs(lignes) == calculs(t, x, y, 3)
    cpp = generated(d)
    etroit = t in ("i8", "u8", "i16", "u16")
    assert (f"const {CPP[t]} add_n4 = static_cast<{CPP[t]}>(x + y);" if etroit else f"const {CPP[t]} add_n4 = x + y;") in cpp
    if t in ENTIERS:
        assert (f"= static_cast<{CPP[t]}>(~x);" if etroit else f"const {CPP[t]} not_") in cpp and "flrt::shift_left(x, n)" in cpp
        assert ("std::abs(x)" in cpp) == signe(t) and ("0 - x" in cpp) == (not signe(t))   # ni opposé ni valeur absolue d'un non signé par le signe
    # D'autres valeurs, par la ligne de commande : les limites du type, où tout déborde.
    if t in ENTIERS:
        lo, hi = bornes(t)
        for x2, y2, n2 in ((hi, 1, largeur(t) - 1), (lo, hi, 1), (hi, hi, 0)) + (((-1, 2, 5),) if signe(t) else ()):
            lignes, _ = lance(d, f"--x={x2}", f"--y={y2}", f"--n={n2}")
            assert valeurs(lignes) == calculs(t, x2, y2, n2), (x2, y2, n2)
    else:
        lignes, _ = lance(d, "--x=0.75", "--y=0.5")
        assert valeurs(lignes) == calculs(t, 0.75, 0.5, 3)
    if t in ("i8", "u16", "u32", "i64", "u64", "f32"):
        strict(d)


# --- les conversions -----------------------------------------------------------------------------------------------------------

def test_conversions(tmp_path):
    """D'un flottant vers un entier : arrondi au plus proche et borné. D'un entier vers un entier plus étroit : ses
    bits de poids faible. Par un bloc « Vers… », ou d'office sur le fil qui arrive à une variable de ce type."""
    flottants = [300.7, -1.5, 2.5, 3.5, 1e30, -1e30, 127.5, -128.5, 65535.5, 4294967295.0, 9.3e18, 1.9e19, 0.49]
    entiers = [300, -1, 65537, 2147483648, -2147483649, 9223372036854775807, -129]
    p = Plan()
    F = [constante(p, "f64", f) for f in flottants]
    E = [constante(p, "i64", e) for e in entiers]
    attendu = {}
    for t in ENTIERS:
        for k, f in enumerate(flottants):
            p.sortie(f"{t}_f{k}", (p.bloc("num.to_" + t, x=F[k]), "out"))
            attendu[f"{t}_f{k}"] = str(arrondi(t, f))
        for k, e in enumerate(entiers):
            p.sortie(f"{t}_e{k}", (p.bloc("num.to_" + t, x=E[k]), "out"))
            attendu[f"{t}_e{k}"] = str(boucle(t, e))
        # D'office : la variable dit son type, le fil y est converti.
        ecrite(p, f"{t}_df", t, F[0])
        ecrite(p, f"{t}_de", t, E[3])
        attendu[f"{t}_df"], attendu[f"{t}_de"] = str(arrondi(t, flottants[0])), str(boucle(t, entiers[3]))
    p.sortie("f32_de_f64", (p.bloc("num.to_f32", x=constante(p, "f64", 0.1)), "out"))
    p.sortie("f32_de_i32", (p.bloc("num.to_f32", x=constante(p, "i32", 16777217)), "out"))
    p.sortie("f64_de_f32", (p.bloc("num.to_f64", x=constante(p, "f32", 0.1)), "out"))
    p.sortie("f64_de_u64", (p.bloc("num.to_f64", x=constante(p, "u64", 18446744073709551615)), "out"))
    attendu.update({"f32_de_f64": "0.1", "f32_de_i32": "1.677722e+07", "f64_de_f32": "%.15g" % f32(0.1), "f64_de_u64": "1.84467440737096e+19"})
    d = make_project(str(tmp_path), {"Main": p.vi()})
    lignes, _ = lance(d)
    assert valeurs(lignes) == attendu
    cpp = generated(d)
    assert "flrt::to<uint8_t>(300.7)" in cpp and "flrt::to_i32(300.7)" in cpp                       # d'un flottant : la bibliothèque d'exécution
    assert "u8_de = static_cast<uint8_t>(int64_t{2147483648});" in cpp                               # d'un entier : une conversion du C++
    assert "flrt::to<uint64_t>(int64_t{-1})" in cpp and "static_cast<float>(16777217)" in cpp
    strict(d)
    # La conversion d'office est marquée sur la broche où elle se fait.
    with Server(workspace=str(tmp_path)) as srv:
        status, res = srv.post("/api/check", {"project": "P"})
        assert status == 200
        ecritures = {n["props"]["var"]: n["id"] for n in p.nodes if n["type"] == "var" and n.get("props", {}).get("access") == "write"}
        marques = res["vis"]["Main"]["coerced"]
        assert ecritures["u8_df"] + ".in" in marques and ecritures["i64_de"] + ".in" not in marques


# --- constantes et valeurs initiales ---------------------------------------------------------------------------------------------

def test_constantes_et_valeurs_initiales(tmp_path):
    """Une constante dit son type ; elle s'écrit dans ce type et dans sa base. Une variable, une globale de ces types
    ont leur valeur initiale ; un entier de 64 bits qu'un nombre JSON ne porterait pas exactement s'écrit en chaîne."""
    p = Plan()
    cas = [("u8", 200, {}), ("u8", 15, {"base": "hex"}), ("i8", -1, {"base": "hex"}), ("i8", -5, {}), ("i16", -32768, {}), ("u16", 65535, {"base": "bin"}),
           ("u32", 4000000000, {}), ("u32", 4294967295, {"base": "hex"}), ("i64", -9223372036854775808, {}), ("i64", 9223372036854775807, {}),
           ("i64", -1, {"base": "hex"}), ("u64", 18446744073709551615, {}), ("u64", 255, {"base": "hex"}), ("f32", 0.1, {}), ("f32", -2.5, {}),
           ("i32", 7, {}), ("f64", 0.25, {})]
    attendu = {}
    for k, (t, v, props) in enumerate(cas):
        p.sortie(f"k{k}", constante(p, t, v, **props))
        attendu[f"k{k}"] = texte(t, v)
    for t, v in (("u8", 250), ("i16", -300), ("u64", 18446744073709551615), ("i64", -9007199254740993), ("f32", 1.25)):
        p.sortie("v_" + t, entree(p, "var_" + t, t, ecrit(t, v), portee="local"))
        attendu["v_" + t] = texte(t, v)
    for t, v in (("u8[]", [1, 2, 255]), ("i64[]", [1, "-9223372036854775808"]), ("f32[]", [0.5, 0.1]), ("u16[][]", [[1, 2], [65535]])):
        p.sortie("t_" + t.replace("[]", "_"), entree(p, "tab_" + t.replace("[]", "_"), t, v, portee="local"))
    attendu.update({"t_u8_": "[1, 2, 255]", "t_i64_": "[1, -9223372036854775808]", "t_f32_": "[0.5, 0.1]", "t_u16__": "[[1, 2], [65535]]"})
    p.sortie("g_u8", (p.pose(rd(p.suivant(), "g1", 0, 0)), "out"))
    p.sortie("g_u64", (p.pose(rd(p.suivant(), "g2", 0, 0)), "out"))
    attendu.update({"g_u8": "129", "g_u64": "18446744073709551615"})
    # Une constante tableau dit de même le type de ses éléments : des octets pour une trame.
    for nom, bloc, t, v, props in (("c_trame", "const.i32_array", "u8[]", [2, 16, 255], {"base": "hex"}), ("c_simples", "const.f64_array", "f32[]", [1.5, 0.1], {}),
                                   ("c_grands", "const.i32_array", "u64[]", [1, "18446744073709551615"], {}), ("c_courts", "const.i32_array", "i16[]", [-1, 2], {"base": "hex"}),
                                   ("c_i32", "const.i32_array", "i32[]", [1, -2], {}), ("c_vide", "const.i32_array", "u8[]", [], {})):
        p.sortie(nom, (p.pose(node(p.suivant(), bloc, 0, 0, value=v, type=t, **props)), "out"))
    attendu.update({"c_trame": "[2, 16, 255]", "c_simples": "[1.5, 0.1]", "c_grands": "[1, 18446744073709551615]", "c_courts": "[-1, 2]", "c_i32": "[1, -2]",
                    "c_vide": "[]"})
    globales = [{"id": "g1", "name": "voie", "type": "u8", "default": 129, "base": "hex"},
                {"id": "g2", "name": "masque", "type": "u64", "default": "18446744073709551615"}]
    d = make_project(str(tmp_path), {"Main": p.vi()}, globals=globales)
    lignes, _ = lance(d)
    assert valeurs(lignes) == attendu
    cpp = generated(d)
    for type_cpp, elements in (("uint8_t", "0x02, 0x10, 0xFF"), ("float", "1.5f, 0.1f"), ("uint64_t", "1, 18446744073709551615u"),
                               ("int16_t", "static_cast<int16_t>(0xFFFF), 0x02"), ("int32_t", "1, (-2)"), ("uint8_t", "")):
        assert re.search(r"const std::vector<%s> \w+\{%s\};" % (type_cpp, re.escape(elements)), cpp), (type_cpp, elements)
    for ecriture in ("= uint8_t{200};", "= uint8_t{0x0F};", "= static_cast<int8_t>(0xFF);", "= int8_t{-5};", "= int16_t{-32768};",
                     "= uint16_t{0b1111'1111'1111'1111};", "= uint32_t{4000000000u};", "= uint32_t{0xFFFFFFFFu};",
                     "= int64_t{-9223372036854775807 - 1};", "= int64_t{9223372036854775807};", "= static_cast<int64_t>(0xFFFFFFFFFFFFFFFFu);",
                     "= uint64_t{18446744073709551615u};", "= uint64_t{0xFF};", "= 0.1f;", "= -2.5f;", "= 7;", "= 0.25;"):
        assert ecriture in cpp, ecriture
    for ecriture in ("uint8_t var_u8 = 250;", "int16_t var_i16 = -300;", "uint64_t var_u64 = 18446744073709551615u;",
                     "int64_t var_i64 = -9007199254740993;", "float var_f32 = 1.25f;", "std::vector<uint8_t> tab_u8{1, 2, 255};",
                     "std::vector<int64_t> tab_i64{1, -9223372036854775807 - 1};", "std::vector<float> tab_f32{0.5f, 0.1f};",
                     "std::vector<std::vector<uint16_t>> tab_u16{{1, 2}, {65535}};"):
        assert ecriture in cpp, ecriture
    assert "uint8_t voie = 0x81;" in generated(d, "fl_globals.cpp") and "uint64_t masque = 18446744073709551615u;" in generated(d, "fl_globals.cpp")
    strict(d)


def test_ce_qu_une_constante_refuse(tmp_path):
    """Un type qui n'est pas de ceux de la constante, une valeur qui n'est pas de son type."""
    def verifie(n):
        return check(tmp_path, {"Main": ([n, node("n2", "console.print", 200, 0)], [wire(1, ("n1", "out"), ("n2", "x"))])})
    for n, message in (
            (node("n1", "const.i32", 0, 0, value=1, type="f32"), "« Constante entière » ne peut pas être de type « f32 »."),
            (node("n1", "const.f64", 0, 0, value=1, type="u8"), "« Constante numérique » ne peut pas être de type « u8 »."),
            (node("n1", "const.i32", 0, 0, value=1, type="Octet"), "« Constante entière » ne peut pas être de type « Octet »."),
            (node("n1", "const.i32", 0, 0, value=300, type="u8"), "La valeur 300 n'est pas celle d'un entier (U8)."),
            (node("n1", "const.i32", 0, 0, value=-1, type="u64"), "La valeur -1 n'est pas celle d'un entier (U64)."),
            (node("n1", "const.i32", 0, 0, value=1.5, type="i16"), "La valeur 1.5 n'est pas celle d'un entier (I16)."),
            (node("n1", "const.i32", 0, 0, value="12", type="i16"), "La valeur \"12\" n'est pas celle d'un entier (I16)."),
            (node("n1", "const.i32", 0, 0, value="18446744073709551616", type="u64"), "n'est pas celle d'un entier (U64)."),
            (node("n1", "const.i32", 0, 0, value=9007199254740994, type="i64"), "n'est pas celle d'un entier (I64).")):
        code, out = verifie(n)
        assert code == 1 and message in out, out
    # Une chaîne de chiffres vaut pour un entier de 64 bits, quelle que soit sa valeur.
    code, out = verifie(node("n1", "const.i32", 0, 0, value="12", type="i64"))
    assert code == 0, out
    # Une constante tableau : un tableau de nombres de son type, et rien d'autre ; chacun de ses éléments en est un.
    for n, message in (
            (node("n1", "const.i32_array", 0, 0, value=[1], type="f64[]"), "« Constante tableau d'entiers » ne peut pas être de type « f64[] »."),
            (node("n1", "const.i32_array", 0, 0, value=[1], type="u8"), "« Constante tableau d'entiers » ne peut pas être de type « u8 »."),
            (node("n1", "const.i32_array", 0, 0, value=[1], type="u8[][]"), "« Constante tableau d'entiers » ne peut pas être de type « u8[][] »."),
            (node("n1", "const.f64_array", 0, 0, value=[1], type="u8[]"), "« Constante tableau » ne peut pas être de type « u8[] »."),
            (node("n1", "const.i32_array", 0, 0, value=[1, 300, 2], type="u8[]"), "La valeur 300 n'est pas celle d'un entier (U8)."),
            (node("n1", "const.i32_array", 0, 0, value=[1, [2]], type="u8[]"), "La valeur [2] n'est pas celle d'un entier (U8)."),
            (node("n1", "const.i32_array", 0, 0, value=7, type="u8[]"), "La valeur de « Constante tableau d'entiers » n'est pas un tableau."),
            (node("n1", "const.f64_array", 0, 0, value=[1.5, "2"], type="f32[]"), "La valeur \"2\" n'est pas celle d'un flottant (SGL).")):
        code, out = verifie(n)
        assert code == 1 and message in out, out


def test_valeurs_initiales_refusees(tmp_path):
    """Une valeur initiale qui n'est pas celle d'un nombre du type déclaré : d'une variable, d'une globale, d'un
    champ de cluster, d'un élément de tableau. Les valeurs d'un i32 ou d'un f64 restent prises comme avant."""
    p = Plan()
    p.sortie("a", entree(p, "octet", "u8", 300, portee="local"))
    p.sortie("b", entree(p, "liste", "i8[]", [1, 200, 3], portee="local"))
    p.sortie("c", entree(p, "reel", "f32", "1.5", portee="local"))
    p.sortie("d", entree(p, "grand", "i64", 9007199254740994, portee="local"))
    p.sortie("e", entree(p, "ancien", "i32", 2.5, portee="local"))        # comme avant : 2
    p.sortie("f", entree(p, "ok", "u64", "18446744073709551615", portee="local"))
    d = make_project(str(tmp_path), {"Main": p.vi()}, globals=[{"id": "g1", "name": "seuil", "type": "u16", "default": -1}])
    with open(os.path.join(d, "types.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "types": [{"id": "t1", "kind": "cluster", "name": "Trame", "fields": [
            {"id": "f1", "name": "longueur", "type": "u8", "default": 256}, {"id": "f2", "name": "octets", "type": "u8[]", "default": [0, 255]}]}]}, f)
    code, out = cli("check", d)
    assert code == 1, out
    for message in ("La valeur initiale de la variable « octet » (300) n'est pas celle d'un entier (U8).",
                    "La valeur initiale de la variable « liste » (200) n'est pas celle d'un entier (I8).",
                    "La valeur initiale de la variable « reel » (\"1.5\") n'est pas celle d'un flottant (SGL).",
                    "La valeur initiale de la variable « grand » (9007199254740994) n'est pas celle d'un entier (I64).",
                    "La valeur initiale de la variable globale « seuil » (-1) n'est pas celle d'un entier (U16).",
                    "La valeur initiale du champ « longueur » du type « Trame » (256) n'est pas celle d'un entier (U8)."):
        assert message in out, out
    assert out.count("n'est pas celle d'un") == 6, out
    # La faute d'un type du projet arrête la génération, comme toute faute de types.json.
    code, out = cli("gen", d)
    assert code != 0 and "Les types du projet contiennent des erreurs" in out, out


# --- la ligne de commande ----------------------------------------------------------------------------------------------------------

def test_les_entrees_du_programme(tmp_path):
    """Les entrées du VI principal se lisent sur la ligne de commande dans leur type, en décimal, en hexadécimal ou
    en binaire ; ce qui n'y tient pas est refusé. Une sortie entière s'affiche dans sa base."""
    p = Plan()
    for t in TYPES:
        p.sortie("s_" + t, entree(p, "e_" + t, t, 1))
    p.sortie("s_tab", entree(p, "tab", "u8[]", [1, 2]))
    p.sortie("s_reels", entree(p, "reels", "f32[]", [0.5]))
    for v in p.variables:
        if v["name"] in ("s_u8", "s_i16", "s_tab"):
            v["base"], v["type"] = "hex", {"s_u8": "u8", "s_i16": "i16", "s_tab": "u8[]"}[v["name"]]
    d = make_project(str(tmp_path), {"Main": p.vi()})
    lignes, _ = lance(d)
    assert valeurs(lignes) == dict({"s_" + t: "1" for t in TYPES}, s_u8="0x01", s_i16="0x01", s_tab="[0x01, 0x02]", s_reels="[0.5]")
    lignes, _ = lance(d, "--e_u8=0xFF", "--e_i8=-128", "--e_i16=0xFFFF", "--e_u16=0b1111", "--e_u32=4_000_000_000", "--e_i64=-9223372036854775808",
                      "--e_u64=18446744073709551615", "--e_f32=0.1", "--e_f64=0.1", "--e_i32=-7", "--tab=0x10,255", "--reels=1.5,0.25")
    assert valeurs(lignes) == {"s_i8": "-128", "s_u8": "0xFF", "s_i16": "0xFFFF", "s_u16": "15", "s_i32": "-7", "s_u32": "4000000000",
                               "s_i64": "-9223372036854775808", "s_u64": "18446744073709551615", "s_f32": "0.1", "s_f64": "0.1",
                               "s_tab": "[0x10, 0xFF]", "s_reels": "[1.5, 0.25]"}
    for arg, pourquoi in (("--e_u8=256", "entier 8 bits sans signe attendu"), ("--e_i8=128", "entier 8 bits attendu"),
                          ("--e_u64=-1", "entier 64 bits sans signe attendu"), ("--e_f32=x", "nombre attendu"), ("--tab=1,300", "entier 8 bits sans signe attendu")):
        code, out = cli("run", d, "--", arg)
        assert code != 0 and pourquoi in out, out
    code, out = cli("run", d, "--", "--help")
    assert "--e_u8   e_u8 (entier (U8), défaut : 1)" in out and "--e_f32   e_f32 (flottant (SGL), défaut : 1)" in out, out
    assert "[--e_u64=<entier>]" in out and "[--e_f32=<nombre>]" in out and "--tab   tab (tableau d'entiers (U8), défaut : 1,2)" in out
    assert 'args.get_int<uint8_t>("e_u8", uint8_t{1})' in generated(d, "main.cpp") and 'args.get_int_array<uint8_t>("tab"' in generated(d, "main.cpp")
    strict(d)


# --- tableaux, boucles, sous-VI ----------------------------------------------------------------------------------------------------

def test_tableaux_boucles_et_sous_vi(tmp_path):
    """Un tableau d'octets se parcourt, se trie, se cherche ; N vient d'un octet ; un registre garde son type et
    reboucle ; un sous-VI prend et rend ces types, y compris par la liste variable du C, où un octet passe en int."""
    # Le sous-VI : moitié(x : u8, gain : f32) -> (i64, f32), et la somme d'une liste variable d'octets.
    sv = Plan("s")
    sx, sg = entree(sv, "x", "u8", 0), entree(sv, "gain", "f32", 1.0)
    ecrite(sv, "large", "i64", (sv.bloc("num.mul", x=sx, y=constante(sv, "i64", 1000000000000)), "out"))
    ecrite(sv, "pese", "f32", (sv.bloc("num.mul", x=sx, y=sg), "out"))
    # La liste variable du C : la somme de ses octets, lus un à un.
    lv = Plan("l")
    lv.variables.append(dict(var("vals", "vals", "u8[]", "in"), repeat=True, form="c"))
    lv.variables.append(var("total", "total", "u8", "out"))
    lv.variables.append(var("acc", "acc", "u8", "local", 0))
    compte = (lv.pose(node(lv.suivant(), "argcount", 0, 0)), "out")
    boucle_for = struct(lv.suivant(), "for", 0, 0, 300, 160, frames=[([
        node("a1", "argnext", 20, 20), rd("a2", "acc", 20, 80), node("a3", "num.add", 120, 40), wr("a4", "acc", 220, 40)],
        [wire("lw1", ("a1", "out"), ("a3", "x")), wire("lw2", ("a2", "out"), ("a3", "y")), wire("lw3", ("a3", "out"), ("a4", "in"))])])
    fid = lv.pose(boucle_for)
    lv.fil(compte, (fid, "n"))
    fin = lv.pose(rd(lv.suivant(), "acc", 0, 0))
    lv.fil((fin, "out"), (lv.pose(wr(lv.suivant(), "total", 0, 0)), "in"))

    p = Plan()
    T = entree(p, "t", "u8[]", [200, 3, 100, 7])
    p.sortie("taille", (p.bloc("arr.size", a=T), "out"))
    p.sortie("trie", (p.bloc("arr.sort", a=T), "out"))
    p.sortie("somme", (p.bloc("arr.sum", a=T), "out"))
    mm = p.bloc("arr.minmax", a=T)
    p.sortie("max", (mm, "max"))
    p.sortie("imax", (mm, "imax"))
    p.sortie("moyenne", (p.bloc("arr.mean", a=T), "out"))
    p.sortie("double", (p.bloc("num.add", x=T, y=T), "out"))                      # élément par élément : chaque octet reboucle
    p.sortie("plus_un_i32", (p.bloc("num.add", x=T, y=1), "out"))                 # avec un entier de 32 bits : un tableau de 32 bits
    p.sortie("element", (p.bloc("arr.index", a=T, i=constante(p, "u8", 2)), "out"))   # l'indice vient d'un octet
    # Une boucle For dont N est un octet, et un registre d'octet qui reboucle : 5 tours de + 60.
    N = entree(p, "tours", "u8", 5)
    boucle_for = struct(p.suivant(), "for", 0, 0, 260, 140, tunnels=[("r1", "shift", 40), ("t2", "out", 100, "index")], frames=[([
        node("b1", "num.add", 60, 30), node("b2", "const.i32", 10, 90, value=60, type="u8")],
        [wire("bw1", ("@", "r1"), ("b1", "x")), wire("bw2", ("b2", "out"), ("b1", "y")), wire("bw3", ("b1", "out"), ("@", "r1")),
         wire("bw4", ("b1", "out"), ("@", "t2"))])])
    fid = p.pose(boucle_for)
    for w in boucle_for["frames"][0]["wires"]:
        w["from"] = [fid if e == "@" else e for e in w["from"]]
        w["to"] = [fid if e == "@" else e for e in w["to"]]
    p.fil(N, (fid, "n"))
    p.fil(constante(p, "u8", 10), (fid, "r1"))
    p.sortie("registre", (fid, "r1"))
    p.sortie("suite", (fid, "t2"))
    # Les sous-VI.
    appel = p.bloc("subvi", {"vi": "Moitie"}, x=constante(p, "u8", 200), gain=constante(p, "f32", 0.5))
    p.sortie("large", (appel, "large"))
    p.sortie("pese", (appel, "pese"))
    liste = p.bloc("subvi", {"vi": "Liste", "repeat": 3}, vals=constante(p, "u8", 200), vals2=constante(p, "u8", 100), vals3=7)
    p.sortie("total", (liste, "total"))
    d = make_project(str(tmp_path), {"Main": p.vi(), "Moitie": sv.vi(), "Liste": lv.vi()})
    code, out = cli("check", d)
    assert code == 0, out
    lignes, _ = lance(d)
    assert valeurs(lignes) == {"taille": "4", "trie": "[3, 7, 100, 200]", "somme": "54", "max": "200", "imax": "0", "moyenne": "77.5",
                               "double": "[144, 6, 200, 14]", "plus_un_i32": "[201, 4, 101, 8]", "element": "100", "registre": "54",
                               "suite": "[70, 130, 190, 250, 54]", "large": "200000000000000", "pese": "100", "total": "51"}
    cpp = generated(d)
    assert "std::vector<int32_t> add_" in cpp and "flrt::map_n([](uint8_t e0, uint8_t e1) -> uint8_t { return static_cast<uint8_t>(e0 + e1); }" in cpp
    liste_cpp = generated(d, "vi_Liste.cpp")
    assert "static_cast<uint8_t>(va_arg(vals, int))" in liste_cpp, liste_cpp   # un octet arrive en int dans une liste variable
    strict(d)


# --- fichiers INI et JSON, complexes, matrices ----------------------------------------------------------------------------------------

def test_ini_json_complexes_et_matrices(tmp_path):
    """Un fichier INI ou JSON connaît l'entier de 32 bits et le double : un octet y passe en 32 bits, un flottant
    simple en double ; un entier plus large est à convertir d'abord. Un complexe, une matrice prennent tout nombre réel."""
    ini = str(tmp_path / "reglages.ini").replace("\\", "/")
    p = Plan()
    e1 = p.bloc("ini.write", p=ini, section="banc", key="voie", value=constante(p, "u8", 200))
    e2 = p.bloc("ini.write", p=(e1, "out"), section="banc", key="gain", value=constante(p, "f32", 0.5))
    l1 = p.bloc("ini.read", p=(e2, "out"), section="banc", key="voie", fallback=constante(p, "i16", -1))
    p.sortie("voie", (l1, "out"))
    ecrite(p, "voie_u8", "u8", (l1, "out"))
    p.sortie("gain", (p.bloc("ini.read", p=(e2, "out"), section="banc", key="gain", fallback=constante(p, "f32", 0.0)), "out"))
    p.sortie("json", (p.bloc("json.text_write", text="{}", at="t", value=entree(p, "t", "u16[]", [1, 65535])), "out"))
    p.sortie("complexe", (p.bloc("num.add", x=constante(p, "u8", 3), y=(p.bloc("num.complex", re=constante(p, "f32", 0.5), im=constante(p, "i64", 2)), "out")), "out"))
    p.sortie("det", (p.bloc("alg.det", a=entree(p, "m", "u8[][]", [[1, 2], [3, 4]])), "out"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    code, out = cli("check", d)
    assert code == 0, out
    lignes, _ = lance(d)
    assert valeurs(lignes) == {"voie": "200", "voie_u8": "200", "gain": "0.5", "json": '{"t": [1, 65535]}', "complexe": "3.5+2i", "det": "-2"}
    cpp = generated(d)
    assert "flrt::ini_write<int32_t>(" in cpp and "flrt::ini_write<double>(" in cpp and "flrt::json_written<std::vector<int32_t>>(" in cpp
    # La valeur lue est un entier de 32 bits, quel que soit le type du repli.
    assert re.search(r"int32_t read_n\d+_out\{\};", cpp) and "flrt::ini_read<int32_t>(" in cpp and "static_cast<int32_t>(int16_t{-1})" in cpp
    strict(d)
    # Un entier qui ne tient pas dans 32 bits signés : à convertir d'abord.
    for t in ("u32", "i64", "u64"):
        q = Plan()
        q.sortie("texte", (q.bloc("json.text_write", text="{}", at="v", value=constante(q, t, 1)), "out"))
        code, out = check(tmp_path / t, {"Main": q.vi()})
        assert code == 1 and f"reçu entier ({SIGLE[t]}). Un entier s'y écrit sur 32 bits, signé : convertissez celui-ci" in out, out


def test_blocs_de_bits_melanges(tmp_path):
    """Les blocs de bits prennent tout entier ; un flottant y devient un entier de 32 bits, comme avant ; deux
    types d'entiers donnent leur type commun ; la valeur d'un champ garde son type ; rien de câblé : un i32."""
    p = Plan()
    U8, U32, F = entree(p, "a", "u8", 0xC8), entree(p, "r", "u32", 0xFF00FF00), entree(p, "f", "f64", 6.7)
    p.sortie("u8_et_u32", (p.bloc("bits.and", x=U8, y=U32), "out"))            # u32
    p.sortie("flottant", (p.bloc("bits.or", x=F, y=1), "out"))                  # 7 | 1, en i32
    p.sortie("u8_et_f", (p.bloc("bits.xor", x=U8, y=F), "out"))                 # u8 et i32 : i32
    p.sortie("loge", (p.bloc("bits.set_field", x=U32, v=U8, pos=4, width=8), "out"))   # un octet logé dans 32 bits
    p.sortie("loge_f", (p.bloc("bits.set_field", x=U8, v=F, pos=0, width=4), "out"))    # la valeur, un flottant : 7, en i32
    p.sortie("compte", (p.bloc("bits.count", x=entree(p, "g", "u64", "18446744073709551615")), "out"))
    p.sortie("signe_perdu", (p.bloc("bits.shr", x=entree(p, "s", "i64", -8), n=1, signe=False), "out"))
    d = make_project(str(tmp_path), {"Main": p.vi()})
    lignes, _ = lance(d)
    assert valeurs(lignes) == {"u8_et_u32": str(0xC8 & 0xFF00FF00), "flottant": "7", "u8_et_f": str(0xC8 ^ 7), "loge": str((0xFF00FF00 & ~0xFF0) | (0xC8 << 4)),
                               "loge_f": str((0xC8 & ~0xF) | 7), "compte": "64", "signe_perdu": str((2 ** 64 - 8) >> 1)}
    cpp = generated(d)
    assert "const uint32_t and_" in cpp and "const int32_t or_" in cpp and "flrt::to_i32(f)" in cpp
    assert re.search(r"const uint32_t set_field_\w+ = flrt::with_bit_field\(r, a, 4, 8\);", cpp), cpp
    strict(d)
    # Sans rien de câblé, un bloc de bits calcule sur des entiers de 32 bits ; il refuse une chaîne, un complexe.
    code, out = check(tmp_path / "vide", {"Main": ([node("n1", "bits.not", 0, 0)], [])})
    assert code == 1 and "L'entrée « x » de « Non bit à bit » n'est pas câblée." in out
    for valeur, recu in (("abc", "chaîne"), ([1.0, 2.0], "complexe (CDB)")):
        q = Plan()
        source = q.k(valeur) if isinstance(valeur, str) else (q.pose(node(q.suivant(), "const.c64", 0, 0, value=valeur)), "out")
        q.sortie("s", (q.bloc("bits.not", x=source), "out"))
        code, out = check(tmp_path / recu[:5], {"Main": q.vi()})
        assert code == 1 and "attendu numérique, reçu " + recu in out, out


# --- le format des fichiers -----------------------------------------------------------------------------------------------------------

def test_format_26(tmp_path):
    """Un VI qui emploie un des nouveaux types, ou une constante qui dit son type, s'écrit au format 26 ; les
    autres gardent le leur. Un format à venir n'est pas lu."""
    d = make_project(str(tmp_path), {"Main": ([], [])})

    def lu():
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            return json.load(f)["format"]

    with Server(workspace=str(tmp_path)) as srv:
        save = lambda data: srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": dict({"format": 18, "description": ""}, **data)})[0]
        vide = {"nodes": [], "wires": []}
        for t in ("u8", "i8", "i16", "u16", "u32", "i64", "u64", "f32", "u8[]", "f32[][]", "queue<u16>", "notifier<i64[]>"):
            assert save({"diagram": vide, "variables": [var("v1", "v", t)]}) == 200 and lu() == 26, t
        for t in ("i32", "f64", "i32[]", "queue<f64>", "string", "bool", "c64"):
            assert save({"diagram": vide, "variables": [var("v1", "v", t)]}) == 200 and lu() < 25, t
        for n in (node("n1", "const.i32", 0, 0, value=1, type="u8"), node("n1", "const.f64", 0, 0, value=1, type="f32"),
                  node("n1", "const.i32", 0, 0, value=1, type="i32"),
                  node("n1", "code", 0, 0, title="", text="", inputs=[{"id": "i1", "name": "e", "type": "u8"}], outputs=[]),
                  node("n1", "code", 0, 0, title="", text="", inputs=[], outputs=[{"id": "o1", "name": "s", "type": "i64[]"}])):
            assert save({"diagram": {"nodes": [n], "wires": []}}) == 200 and lu() == 26, n
        for n in (node("n1", "const.i32", 0, 0, value=1), node("n1", "const.f64", 0, 0, value=1), node("n1", "num.to_u8", 0, 0), node("n1", "bits.and", 0, 0)):
            assert save({"diagram": {"nodes": [n], "wires": []}}) == 200 and lu() < 25, n
    with open(os.path.join(d, "Main.vi.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 54, "description": "", "diagram": {"nodes": [], "wires": []}}, f)   # 53 : une case d'un tableur, une branche d'un arbre
    code, out = cli("check", d)
    assert "plus récent que cette version de l'outil" in out, out
