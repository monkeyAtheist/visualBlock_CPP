"""Opérations sur les bits (0.11) : et, ou, ou exclusif, non, décalages, rotation, bits et champs,
octets. L'entier 32 bits y est vu comme son motif, en complément à deux.

Les fonctions du runtime sont comparées à Python sur des milliers de valeurs tirées au hasard, bords
compris (décalages négatifs ou de 32 bits et plus, positions hors de 0 à 31) ; puis chaque bloc est
exécuté une fois dans un programme généré, compilé sans avertissement.

    python3 -m pytest tests/test_bits.py
"""
import json
import os
import random

from harness import ROOT
from runtime_bench import compile_bench, run_bench
from test_arrays import strict
from test_core import node, program_output, run_project, wire
from test_variables import const, show

M = 0xFFFFFFFF


def s32(u):
    u &= M
    return u - (1 << 32) if u & 0x80000000 else u


def shl(x, n):
    if n <= -32 or n >= 32:
        return 0
    return s32((x & M) << n) if n >= 0 else s32((x & M) >> -n)


def shr(x, n, keep):
    if n < 0:
        return 0 if n <= -32 else shl(x, -n)
    fill = keep and x < 0
    if n >= 32:
        return -1 if fill else 0
    return x >> n if fill else s32((x & M) >> n)


def rot(x, n):
    k = n % 32
    return x if k == 0 else s32(((x & M) << k) | ((x & M) >> (32 - k)))


def low(w):
    return 0 if w <= 0 else M if w >= 32 else (1 << w) - 1


def field(x, p, w):
    return 0 if p < 0 or p >= 32 else s32(((x & M) >> p) & low(w))


def set_field(x, v, p, w):
    if p < 0 or p >= 32 or w <= 0:
        return x
    mask = (low(w) << p) & M
    return s32(((x & M) & ~mask) | (((v & M) << p) & mask))


def bit(x, p):
    return 0 <= p < 32 and ((x & M) >> p) & 1 == 1


def with_bit(x, p, on):
    if p < 0 or p >= 32:
        return x
    return s32((x & M) | (1 << p)) if on else s32((x & M) & ~(1 << p))


def toggled(x, p):
    return x if p < 0 or p >= 32 else s32((x & M) ^ (1 << p))


def byte_of(x, k):
    return 0 if k < 0 or k > 3 else ((x & M) >> (8 * k)) & 0xFF


def from_bytes(b3, b2, b1, b0):
    return s32(((b3 & 0xFF) << 24) | ((b2 & 0xFF) << 16) | ((b1 & 0xFF) << 8) | (b0 & 0xFF))


EDGES = [0, 1, -1, 2, -2, 0x7FFFFFFF, -0x80000000, 0x55555555, s32(0xAAAAAAAA), 0xFF, 0x80, s32(0xF0F0F0F0)]


def values(rng, n):
    return EDGES + [rng.randint(-2**31, 2**31 - 1) for _ in range(n)]


def test_les_fonctions_du_runtime_contre_python(tmp_path):
    rng = random.Random(11)
    xs = values(rng, 150)
    shifts = list(range(-40, 41))
    cases = []   # (texte C++, valeur attendue)
    for x in xs:
        y = rng.choice(xs)
        cases += [(f"({x}) & ({y})", x & y), (f"({x}) | ({y})", x | y), (f"({x}) ^ ({y})", x ^ y), (f"~({x})", ~x),
                  (f"flrt::ones_count({x})", bin(x & M).count("1"))]
        for n in rng.sample(shifts, 6) + [0, 31, 32, -32]:
            keep = rng.random() < 0.5
            cases += [(f"flrt::shift_left({x}, {n})", shl(x, n)),
                      (f"flrt::shift_right({x}, {n}, {str(keep).lower()})", shr(x, n, keep)),
                      (f"flrt::rotated({x}, {n})", rot(x, n))]
        for _ in range(4):
            p, w, v = rng.randint(-2, 34), rng.randint(-1, 33), rng.choice(xs)
            on = rng.random() < 0.5
            cases += [(f"flrt::bit_field({x}, {p}, {w})", field(x, p, w)),
                      (f"flrt::with_bit_field({x}, {v}, {p}, {w})", set_field(x, v, p, w)),
                      (f"(flrt::bit_set({x}, {p}) ? 1 : 0)", int(bit(x, p))),
                      (f"flrt::with_bit({x}, {p}, {str(on).lower()})", with_bit(x, p, on)),
                      (f"flrt::toggled_bit({x}, {p})", toggled(x, p))]
        k = rng.randint(-1, 4)
        b = [rng.choice(xs) for _ in range(4)]
        cases += [(f"flrt::byte_of({x}, {k})", byte_of(x, k)), (f"flrt::from_bytes({b[0]}, {b[1]}, {b[2]}, {b[3]})", from_bytes(*b))]
    # Les littéraux C++ : -2147483648 s'écrit (-2147483647 - 1).
    lines = [f'    std::printf("%d\\n", static_cast<int>({text.replace("-2147483648", "(-2147483647 - 1)")}));' for text, _ in cases]
    source = '#include <cstdio>\n#include "fl_runtime.h"\nint main()\n{\n' + "\n".join(lines) + "\n    return 0;\n}\n"
    code, out = run_bench(compile_bench(tmp_path, source))
    assert code == 0, out
    assert len(out) == len(cases)
    for (text, expected), got in zip(cases, out):
        assert int(got) == expected, (text, got, expected)


# --- les blocs, dans un programme généré ----------------------------------------------------------

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as f:
    CORE = json.load(f)
    BLOCKS = {b["id"]: b for b in CORE["blocks"]}


def test_chaque_bloc_dans_un_programme(tmp_path):
    rows = [   # (bloc, entrées, sorties attendues)
        ("bits.and", [0x0F0F, 0x00FF], [0x000F]), ("bits.or", [0x0F00, 0x00F0], [0x0FF0]),
        ("bits.xor", [0xFF, 0x0F], [0xF0]), ("bits.not", [0], [-1]),
        ("bits.shl", [1, 31], [-2147483648]), ("bits.shr", [-8, 1, True], [-4]), ("bits.shr", [-8, 1, False], [0x7FFFFFFC]),
        ("bits.rotate", [s32(0x80000001), 1], [3]), ("bits.test", [0xA5, 2], ["true"]),
        ("bits.set", [0, 31, True], [-2147483648]), ("bits.toggle", [0xFF, 0], [0xFE]),
        ("bits.field", [0xA5, 4, 4], [0xA]), ("bits.set_field", [0xA5, 0x3, 4, 4], [0x35]),
        ("bits.count", [-1], [32]), ("bits.join_bytes", [0x12, 0x34, 0x56, 0x78], [0x12345678]),
        ("bits.split_bytes", [s32(0xDEADBEEF)], [0xDE, 0xAD, 0xBE, 0xEF]),
    ]
    nodes, wires, expected = [], [], []
    k = 0
    for row, (block, inputs, outputs) in enumerate(rows):
        k += 20
        y = 20 + 90 * row
        pins = BLOCKS[block]["inputs"]
        for j, value in enumerate(inputs):
            typ = "bool" if isinstance(value, bool) else "i32"
            nodes.append(const(f"n{k + j + 1}", typ, value, 20, y + 20 * j))
            wires.append(wire(k + j + 1, (f"n{k + j + 1}", "out"), (f"n{k}", pins[j]["id"])))
        nodes.append(node(f"n{k}", block, 200, y))
        for j, out in enumerate(BLOCKS[block]["outputs"]):
            nodes.append(show(f"n{k + 10 + j}", 400, y + 20 * j))
            wires.append(wire(k + 10 + j, (f"n{k}", out["id"]), (f"n{k + 10 + j}", "x")))
        expected += [str(v) for v in outputs]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    assert program_output(out) == expected
    strict(d)


def test_la_famille_bits_suit_les_booleens():
    cats = CORE["categories"]
    assert cats.index("Bits") == cats.index("Booléen") + 1
    bits = [b for b in CORE["blocks"] if b["category"] == "Bits"]
    assert len(bits) == 15
    assert {b["group"] for b in bits} == {"Opérations", "Bits et champs", "Octets"}
