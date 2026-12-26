"""Fonctions de chaînes (0.11) : sous-chaîne, recherche, remplacement, découpage, jonction, espaces,
majuscules et minuscules, nombres et entiers en texte, codes des caractères.

Une chaîne est de l'UTF-8 ; positions et longueurs s'y comptent en caractères. Les fonctions du
runtime (fl_text.h) sont comparées à celles de Python sur des chaînes tirées au hasard, accents,
grec, cyrillique et emoji compris ; puis chaque bloc est exécuté dans un programme généré.

    python3 -m pytest tests/test_chaines.py
"""
import json
import math
import os
import random

from harness import ROOT
from runtime_bench import compile_bench, cpp_bytes, cpp_string, run_bench
from test_arrays import strict
from test_core import node, program_output, run_project, wire
from test_variables import const, show

M = 0xFFFFFFFF

# Lettres que la correspondance simple de majuscules et minuscules connaît, telle que Python la fait.
# Écartées : ß, µ, İ, ŉ, ΐ, ΰ, dont Python fait plusieurs caractères ou une lettre grecque ; Σ, que
# Python met en minuscule selon sa place dans le mot (σ ou ς).
CASED = ([chr(c) for c in range(0x41, 0x5B)] + [chr(c) for c in range(0x61, 0x7B)]
         + [chr(c) for c in range(0xC0, 0x100) if c not in (0xD7, 0xDF, 0xF7)]
         + [chr(c) for c in range(0x100, 0x180) if c not in (0x130, 0x149)]
         + [chr(c) for c in [0x386, *range(0x388, 0x38B), 0x38C, *range(0x38E, 0x3CF)] if c not in (0x390, 0x3A2, 0x3A3, 0x3B0)]
         + [chr(c) for c in range(0x400, 0x460)])
OTHERS = list("0123456789 .,;:!?-_/()[]'\"") + ["€", "°", "—", "😀", "中", "\t", "\n"]
BLANKS = " \t\n\r\v\f"


def text(rng, n, alphabet=None):
    alphabet = alphabet or CASED + OTHERS
    return "".join(rng.choice(alphabet) for _ in range(rng.randint(0, n)))


def chars(data):
    """Les caractères d'une suite d'octets, lus comme flrt::next_char : un octet qui ne commence pas
    une séquence UTF-8 complète et valide compte pour un caractère, U+FFFD."""
    out, i = [], 0
    while i < len(data):
        c = data[i]
        more = 0 if c < 0x80 else 1 if c >> 5 == 6 else 2 if c >> 4 == 0xE else 3 if c >> 3 == 0x1E else -1
        cp = c if more == 0 else c & 0x1F if more == 1 else c & 0x0F if more == 2 else c & 0x07
        ok = more >= 0 and i + more < len(data)
        for k in range(1, more + 1):
            if not ok:
                break
            if data[i + k] >> 6 != 2:
                ok = False
            cp = (cp << 6) | (data[i + k] & 0x3F)
        if not ok or cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
            out.append(0xFFFD)
            i += 1
        else:
            out.append(cp)
            i += more + 1
    return out


def parse_i32(s, base=0):
    """flrt::parse_i32, en Python : rend l'entier, ou None."""
    if base != 0 and not 2 <= base <= 36:
        return None
    b = s.encode("utf-8")
    i, n = 0, len(b)
    while i < n and b[i] in b" \t\r\n":
        i += 1
    while n > i and b[n - 1] in b" \t\r\n":
        n -= 1
    sign = i < n and b[i] in b"+-"
    negative = sign and b[i] == ord("-")
    i += 1 if sign else 0

    def prefixed(lower):
        return n - i > 2 and b[i] == ord("0") and b[i + 1] in (ord(lower), ord(lower) - 32)

    if base in (0, 16) and prefixed("x"):
        base, i = 16, i + 2
    elif base in (0, 2) and prefixed("b"):
        base, i = 2, i + 2
    elif base == 8 and prefixed("o"):
        i += 2
    elif base == 0:
        base = 10
    value, digit, separated = 0, False, False
    for c in b[i:n]:
        if c == ord("_"):
            if not digit:
                return None
            digit, separated = False, True
            continue
        d = c - 48 if 48 <= c <= 57 else c - 87 if 97 <= c <= 122 else c - 55 if 65 <= c <= 90 else 99
        if d >= base:
            return None
        value = value * base + d
        if value > M:
            return None
        digit, separated = True, False
    if not digit or separated:
        return None
    if base == 10 or sign:
        if value > (0x80000000 if negative else 0x7FFFFFFF):
            return None
        return -value if negative else value
    return value - (1 << 32) if value > 0x7FFFFFFF else value


def in_base(x, base, digits=0):
    """flrt::in_base, en Python."""
    if base < 2 or base > 36:
        base = 10
    width = max(0, min(32, digits))
    negative = base == 10 and x < 0
    u = -x if negative else x & M
    s = ""
    while True:
        s += "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[u % base]
        u //= base
        if u == 0:
            break
    s = s.ljust(width, "0") + ("-" if negative else "")
    return s[::-1]


def int_text(x, base, digits, prefix):
    if base < 2 or base > 36:
        base = 10
    p = {16: "0x", 2: "0b", 8: "0o"}.get(base, "") if prefix else ""
    return p + in_base(x, base, digits)


# --- le banc : chaque appel écrit une ligne ---------------------------------------------------------

BENCH_HEAD = r"""
#include <cstdio>
#include <string>
#include <vector>
#include "fl_text.h"

// Une chaîne, par ses octets en hexadécimal ; un tableau, par son nombre d'éléments puis ceux-ci.
[[maybe_unused]] static void put(const std::string& s)
{
    for (const char c : s) std::printf("%02x", static_cast<unsigned>(static_cast<unsigned char>(c)));
    std::printf("\n");
}
[[maybe_unused]] static void put(const std::vector<std::string>& a)
{
    std::printf("%zu:", a.size());
    for (std::size_t k = 0; k < a.size(); ++k) {
        if (k) std::printf(",");
        for (const char c : a[k]) std::printf("%02x", static_cast<unsigned>(static_cast<unsigned char>(c)));
    }
    std::printf("\n");
}
[[maybe_unused]] static void put(int32_t x) { std::printf("%d\n", static_cast<int>(x)); }
[[maybe_unused]] static void put(bool x) { std::printf("%s\n", x ? "vrai" : "faux"); }

int main()
{
"""


def hexa(s):
    return (s.encode("utf-8") if isinstance(s, str) else s).hex()


def listing(items):
    return f"{len(items)}:" + ",".join(hexa(x) for x in items)


def run_cases(tmp_path, cases, name="banc"):
    """cases : [(appel C++, lignes attendues, séparées par des \\n)]."""
    source = BENCH_HEAD + "".join(f"    {call};\n" for call, _ in cases) + "    return 0;\n}\n"
    code, out = run_bench(compile_bench(tmp_path, source, name))
    assert code == 0, out
    expected = [(call, line) for call, lines in cases for line in lines.split("\n")]
    assert len(out) == len(expected), out[-3:]
    for (call, line), got in zip(expected, out):
        assert got == line, (call, got, line)


def test_longueur_sous_chaine_et_recherche(tmp_path):
    rng = random.Random(1)
    cases = []
    for _ in range(300):
        s = text(rng, 14)
        S = cpp_string(s)
        cases.append((f"put(flrt::char_count({S}))", str(len(s))))
        start, count = rng.randint(-2, 16), rng.randint(-2, 16)
        expected = s[max(start, 0):] if count < 0 else s[max(start, 0):max(start, 0) + count]
        cases.append((f"put(flrt::substring({S}, {start}, {count}))", hexa(expected)))
        what = s[rng.randint(0, len(s)):][:rng.randint(0, 3)] if rng.random() < 0.7 else text(rng, 2)
        frm = rng.randint(0, len(s) + 2)
        cases.append((f"put(flrt::find_text({S}, {cpp_string(what)}, {frm}))", str(s.find(what, frm))))
        cases.append((f"put(flrt::contains({S}, {cpp_string(what)}))", "vrai" if what in s else "faux"))
        cases.append((f"put(flrt::starts_with({S}, {cpp_string(what)}))", "vrai" if s.startswith(what) else "faux"))
        cases.append((f"put(flrt::ends_with({S}, {cpp_string(what)}))", "vrai" if s.endswith(what) else "faux"))
        i = rng.randint(-1, len(s) + 1)
        cases.append((f"put(flrt::char_code({S}, {i}))", str(ord(s[i]) if 0 <= i < len(s) else -1)))
    # Un départ négatif vaut 0 (Python, lui, compterait depuis la fin).
    cases += [('put(flrt::find_text(std::string("abcabc"), std::string("c"), -3))', "2"),
              ('put(flrt::substring(std::string("abc"), -5, 2))', hexa("ab"))]
    # Des octets qui ne sont pas de l'UTF-8 valide : chacun compte pour un caractère.
    for _ in range(200):
        data = bytes(rng.choice([0x41, 0x80, 0xBF, 0xC3, 0xA9, 0xE2, 0x82, 0xAC, 0xF0, 0x9F, 0xED, 0xA0, 0xF4, 0x90, 0xFF, 0xC0])
                     for _ in range(rng.randint(0, 8)))
        cases.append((f"put(flrt::char_count({cpp_bytes(data)}))", str(len(chars(data)))))
    run_cases(tmp_path, cases)


def test_remplacer_decouper_joindre_et_espaces(tmp_path):
    rng = random.Random(2)
    small = list("ab;, é") + ["\t", "\n", "😀"]
    cases = []
    for _ in range(300):
        s = text(rng, 16, small)
        what = text(rng, 2, small)
        by = text(rng, 3, small)
        expected = s.replace(what, by) if what else s
        cases.append((f"{{ int32_t n = 0; put(flrt::replaced({cpp_string(s)}, {cpp_string(what)}, {cpp_string(by)}, n)); put(n); }}",
                       hexa(expected) + "\n" + str(s.count(what) if what else 0)))
        sep = rng.choice([";", ", ", "é", "ab", "😀"])
        cases.append((f"put(flrt::split_text({cpp_string(s)}, {cpp_string(sep)}))", listing(s.split(sep))))
        cases.append((f"put(flrt::split_text({cpp_string(s)}, std::string()))", listing(s.split())))   # que des blancs ASCII ici
        cases.append((f"put(flrt::trimmed({cpp_string(s)}))", hexa(s.strip(BLANKS))))
        parts = s.split(";")
        cases.append((f"put(flrt::joined(flrt::split_text({cpp_string(s)}, \";\"), {cpp_string(sep)}))", hexa(sep.join(parts))))
    cases += [
        ('put(flrt::joined(std::vector<double>{1.5, 2, -0.25, 1e-7}, std::string(";")))', hexa("1.5;2;-0.25;1e-07")),
        ('put(flrt::joined(std::vector<bool>{true, false}, std::string(", ")))', hexa("true, false")),
        ('put(flrt::joined(std::vector<int32_t>{}, std::string(";")))', hexa("")),
        ('put(flrt::joined(std::vector<std::vector<int32_t>>{{1, 2}, {3}}, std::string(" ")))', hexa("[1, 2] [3]")),
        ('put(flrt::split_text(std::string(""), std::string(";")))', listing([""])),
        ('put(flrt::split_text(std::string("  "), std::string()))', listing([])),
        ('put(flrt::trimmed(std::string("\\v\\f x y \\r\\n")))', hexa("x y")),
    ]
    run_cases(tmp_path, cases)


def test_majuscules_et_minuscules(tmp_path):
    rng = random.Random(3)
    cases = []
    for _ in range(300):
        s = text(rng, 20)
        cases.append((f"put(flrt::to_upper({cpp_string(s)}))", hexa(s.upper())))
        cases.append((f"put(flrt::to_lower({cpp_string(s)}))", hexa(s.lower())))
    # Chaque lettre une à une : toutes celles que la table connaît.
    for c in CASED:
        cases.append((f"put(flrt::to_upper({cpp_string(c)}))", hexa(c.upper())))
        cases.append((f"put(flrt::to_lower({cpp_string(c)}))", hexa(c.lower())))
    # Ce que Python fait autrement : rien ne change, ou un seul caractère pour un seul caractère.
    cases += [(f"put(flrt::to_upper({cpp_string(s)}))", hexa(r)) for s, r in [("ß", "ß"), ("µs", "µS"), ("ŉ", "ŉ"), ("ΐ", "ΐ"), ("ς", "Σ")]]
    cases += [(f"put(flrt::to_lower({cpp_string(s)}))", hexa(r)) for s, r in [("İ", "i"), ("ΟΔΟΣ", "οδοσ"), ("ǅ", "ǅ")]]
    # Les octets d'un UTF-8 invalide restent tels quels.
    invalid = cpp_bytes(bytes([0x61, 0xE9, 0x74, 0xE9]))
    cases.append((f"put(flrt::to_upper({invalid}))", "41e954e9"))
    run_cases(tmp_path, cases)


def test_nombres_et_entiers_en_texte(tmp_path):
    rng = random.Random(4)
    cases = []
    for _ in range(300):
        x = rng.choice([rng.uniform(-1e6, 1e6), rng.uniform(-1, 1), rng.randint(-1000, 1000) + 0.5, 2.675, 1.005, -0.0001])
        d = rng.randint(-1, 19)
        comma = rng.random() < 0.3
        expected = f"{x:.{max(0, min(17, d))}f}"
        if comma:
            expected = expected.replace(".", ",")
        cases.append((f"put(flrt::fixed_text({x!r}, {d}, {str(comma).lower()}))", hexa(expected)))
    inf = "std::numeric_limits<double>::infinity()"
    cases += [("put(flrt::fixed_text(std::nan(\"\"), 2, false))", hexa("nan")),
              (f"put(flrt::fixed_text({inf}, 2, false))", hexa("inf")),
              (f"put(flrt::fixed_text(-{inf}, 2, true))", hexa("-inf"))]
    edges = [0, 1, -1, 255, -2147483648, 2147483647, 0x12345678, -42]
    for _ in range(300):
        x = rng.choice(edges + [rng.randint(-2**31, 2**31 - 1)])
        base = rng.choice([2, 8, 10, 16, 36, rng.randint(0, 40)])
        digits = rng.randint(-1, 40)
        prefix = rng.random() < 0.5
        lit = "(-2147483647 - 1)" if x == -2147483648 else str(x)
        cases.append((f"put(flrt::int_text({lit}, {base}, {digits}, {str(prefix).lower()}))", hexa(int_text(x, base, digits, prefix))))
    # Lecture : le banc et la description en Python s'accordent, et sur des valeurs connues.
    pieces = ["", " ", "+", "-", "0x", "0X", "0b", "0B", "0o", "0", "1", "7", "9", "a", "F", "z", "_", "10", "ff", "FFFFFFFF", "80000000", "2147483648", "\t"]
    for _ in range(600):
        s = "".join(rng.choice(pieces) for _ in range(rng.randint(0, 5)))
        base = rng.choice([0, 0, 2, 8, 10, 16, 36, rng.randint(-1, 40)])
        r = parse_i32(s, base)
        cases.append((f"{{ int32_t x = 7; const bool ok = flrt::text_int({cpp_string(s)}, {base}, x); put(ok); put(x); }}",
                      ("vrai" if r is not None else "faux") + "\n" + str(r if r is not None else 0)))
    known = [("0x1F", 0, 31), ("-0x10", 0, -16), ("0xFFFFFFFF", 0, -1), ("+0xFFFFFFFF", 0, None), ("0b0101_1010", 0, 90),
             (" 1_000 ", 0, 1000), ("1__0", 0, None), ("_1", 0, None), ("1_", 0, None), ("2147483648", 0, None),
             ("-2147483648", 0, -2147483648), ("ff", 16, 255), ("0b1", 16, 0xB1), ("777", 8, 511), ("0o777", 8, 511),
             ("z", 36, 35), ("12", 1, None), ("2,5", 0, None), ("0x", 0, None), ("", 0, None)]
    for s, base, value in known:
        assert parse_i32(s, base) == value, (s, base)
        cases.append((f"{{ int32_t x = 7; const bool ok = flrt::text_int({cpp_string(s)}, {base}, x); put(ok); put(x); }}",
                      ("vrai" if value is not None else "faux") + "\n" + str(value if value is not None else 0)))
    for cp in [65, 233, 0x20AC, 0x1F600, 0, 0xD800, 0x110000, -5, 0x10FFFF]:
        expected = chr(cp) if 0 <= cp <= 0x10FFFF and not 0xD800 <= cp <= 0xDFFF else "�"
        cases.append((f"put(flrt::char_of({cp}))", hexa(expected)))
    run_cases(tmp_path, cases)


# --- les blocs, dans un programme généré ----------------------------------------------------------

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as f:
    CORE = json.load(f)
    BLOCKS = {b["id"]: b for b in CORE["blocks"]}


def program(rows):
    """Chaque ligne : (bloc, {entrée: (type, valeur)}) ; ses sorties sont affichées, de haut en bas."""
    nodes, wires = [], []
    k = 0
    for row, (block, inputs) in enumerate(rows):
        k += 20
        y = 20 + 100 * row
        for j, (pin, (typ, value)) in enumerate(inputs.items()):
            nodes.append(const(f"n{k + j + 1}", typ, value, 20, y + 20 * j))
            wires.append(wire(k + j + 1, (f"n{k + j + 1}", "out"), (f"n{k}", pin)))
        nodes.append(node(f"n{k}", block, 250, y))
        for j, out in enumerate(BLOCKS[block]["outputs"]):
            nodes.append(show(f"n{k + 10 + j}", 450, y + 20 * j))
            wires.append(wire(k + 10 + j, (f"n{k}", out["id"]), (f"n{k + 10 + j}", "x")))
    return nodes, wires


def test_chaque_bloc_dans_un_programme(tmp_path):
    S = lambda v: ("string", v)    # noqa: E731
    I = lambda v: ("i32", v)       # noqa: E731
    rows = [
        ("str.length", {"s": S("Été à Noël")}), ("str.bytes", {"s": S("été")}),
        ("str.sub", {"s": S("température"), "start": I(4), "count": I(4)}), ("str.sub", {"s": S("température"), "start": I(7)}),
        ("str.find", {"s": S("à la mesure, la mesure"), "what": S("mesure")}),
        ("str.find", {"s": S("à la mesure, la mesure"), "what": S("mesure"), "from": I(6)}),
        ("str.contains", {"s": S("ERREUR 42"), "what": S("42")}), ("str.starts", {"s": S("U1;3.3"), "what": S("U1")}),
        ("str.ends", {"s": S("mesures.csv"), "what": S(".CSV")}),
        ("str.replace", {"s": S("1,5;2,5"), "what": S(","), "by": S(".")}),
        ("str.split", {"s": S("U1;3,3;V")}), ("str.split", {"s": S("  un   deux\ttrois "), "sep": S("")}),
        ("str.trim", {"s": S("  réglage \t")}), ("str.upper", {"s": S("Été, œuvre")}), ("str.lower", {"s": S("ÉTÉ, ŒUVRE")}),
        ("str.format", {"x": ("f64", 3.14159)}), ("str.format", {"x": ("f64", 2.5), "places": I(3), "comma": ("bool", True)}),
        ("str.from_int", {"x": I(255)}), ("str.from_int", {"x": I(-1), "base": I(16), "digits": I(0), "prefix": ("bool", True)}),
        ("str.from_int", {"x": I(5), "base": I(2), "digits": I(8)}), ("str.from_int", {"x": I(-42), "base": I(10)}),
        ("str.to_int", {"s": S("0x1F")}), ("str.to_int", {"s": S("12 V")}), ("str.to_int", {"s": S("FF"), "base": I(16)}),
        ("str.code", {"s": S("été"), "pos": I(0)}), ("str.char", {"code": I(0x20AC)}),
    ]
    nodes, wires = program(rows)
    # Fin de ligne et tabulation : deux constantes, jointes par Concaténer. Sans fil entre eux, les
    # affichages se suivent de gauche à droite, puis de haut en bas : tous sont dans la même colonne.
    nodes += [node("n900", "str.newline", 20, 3000), node("n901", "str.tab", 20, 3040), const("n902", "string", "a", 20, 3080),
              node("n903", "str.concat", 250, 3000, repeat=2), show("n904", 450, 3000)]
    wires += [wire(900, ("n902", "out"), ("n903", "a")), wire(901, ("n901", "out"), ("n903", "b")),
              wire(902, ("n900", "out"), ("n903", "b2")), wire(903, ("n903", "out"), ("n904", "x"))]
    # Joindre un tableau de nombres, au séparateur par défaut.
    nodes += [node("n910", "const.f64_array", 20, 3200, value=[1.5, 2, 3]), node("n911", "str.join", 250, 3200), show("n912", 450, 3200)]
    wires += [wire(910, ("n910", "out"), ("n911", "a")), wire(911, ("n911", "out"), ("n912", "x"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    assert program_output(out) == [
        "10", "5", "érat", "ture", "5", "16", "true", "true", "false", "1.5;2.5", "2",
        '["U1", "3,3", "V"]', '["un", "deux", "trois"]', "réglage", "ÉTÉ, ŒUVRE", "été, œuvre", "3.14", "2,500",
        "FF", "0xFFFFFFFF", "00000101", "-42", "31", "true", "0", "false", "255", "true", "233", "€",
        "a\t", "", "1.5;2;3",
    ]
    strict(d)


def test_la_famille_chaine_et_ses_groupes():
    blocks = [b for b in CORE["blocks"] if b["category"] == "Chaîne"]
    assert [b["group"] for b in blocks] == sorted((b["group"] for b in blocks),
                                                  key=["Assembler et découper", "Mesurer et rechercher", "Modifier", "Convertir"].index)
    assert len(blocks) == 35   # 23, onze de plus en 0.24, et « Valeur en chaîne » en 0.39
    # Les blocs qui s'appuient sur fl_text.h l'incluent ; ceux de fl_runtime.h n'en ont pas besoin.
    for b in blocks:
        uses_text = any(f"flrt::{name}(" in (b.get("expr", "") + "".join(b.get("code", [])))
                        for name in ("joined", "split_text", "substring", "find_text", "contains", "starts_with", "ends_with", "replaced",
                                     "trimmed", "to_upper", "to_lower", "fixed_text", "int_text", "text_int", "char_code", "char_of",
                                     "repeated", "padded", "inserted", "removed", "reversed_text", "find_last", "count_text",
                                     "is_number", "trimmed_start", "trimmed_end"))
        assert uses_text == ('"fl_text.h"' in b.get("includes", [])), b["id"]
