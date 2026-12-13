"""Nœuds de format (0.24) : « Formater » (sprintf), « Afficher selon un format » (printf) et « Lire selon
un format » (sscanf). Le format, propriété du nœud, en fait les broches, une par conversion, du type
qu'elle demande ; il est vérifié à l'analyse, et le code appelle le runtime avec le format en littéral.

    python3 -m pytest tests/test_formats.py
"""
from test_arrays import strict
from test_core import cli, make_project, node, program_output, run_project, wire
from test_structures import generated
from test_variables import const, rd, show, var


def fmt(nid, text, x, y, kind="format"):
    return node(nid, kind, x, y, format=text)


def test_formater_les_conversions_de_printf(tmp_path):
    cases = [   # format, valeurs (type, valeur), attendu
        ("Tension : %.2f V", [("f64", 3.256)], "Tension : 3.26 V"),
        ("[%5d] [%-5d] [%05d] [%+d]", [("i32", 42), ("i32", 42), ("i32", 42), ("i32", 42)], "[   42] [42   ] [00042] [+42]"),
        ("%x %X %#x %o %u", [("i32", 255), ("i32", 255), ("i32", 255), ("i32", 8), ("i32", -1)], "ff FF 0xff 10 4294967295"),
        ("%e | %g | %8.3f|", [("f64", 1234.5), ("f64", 0.0001), ("f64", 3.14159)], "1.234500e+03 | 0.0001 |    3.142|"),
        ("%-6s| %.3s %s", [("string", "banc"), ("string", "abcdef"), ("string", "été")], "banc  | abc été"),
        ("%c%c, 100%%", [("i32", 233), ("i32", 65)], "éA, 100%"),
        ("%ld et %lf, %hhd", [("i32", 7), ("f64", 2.5), ("i32", 3)], "7 et 2.500000, 3"),
        ("%d", [("f64", 2.9)], "3"),                               # un flottant sur %d : arrondi, comme partout ailleurs
        ("Sans conversion\\t%%", [], "Sans conversion\t%"),
    ]
    nodes, wires, w = [], [], 0
    for k, (text, values, _) in enumerate(cases):
        y = 60 * k
        nodes += [fmt(f"f{k}", text, 200, y), show(f"s{k}", 420, y)]
        for j, (typ, value) in enumerate(values):
            nodes.append(const(f"c{k}_{j}", typ, value, 20, y))
            w += 1
            wires.append(wire(w, (f"c{k}_{j}", "out"), (f"f{k}", f"v{j + 1}")))
        w += 1
        wires.append(wire(w, (f"f{k}", "out"), (f"s{k}", "x")))
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out[-3000:]
    assert program_output(out) == [c[2] for c in cases]
    cpp = generated(d)
    assert 'const std::string format_f0 = flrt::format("Tension : %.2f V", 3.256);' in cpp
    assert 'flrt::format("%x %X %#x %o %u", static_cast<uint32_t>(255), static_cast<uint32_t>(255), static_cast<uint32_t>(255), static_cast<uint32_t>(8), static_cast<uint32_t>((-1)))' in cpp
    assert 'flrt::format("%s%s, 100%%", flrt::char_of(233), flrt::char_of(65))' in cpp
    assert 'flrt::format("%d et %f, %d", 7, 2.5, 3)' in cpp                       # sans modificateur de longueur
    assert 'const std::string format_f8 = std::string("Sans conversion\\t%");' in cpp
    strict(d)


def test_afficher_selon_un_format(tmp_path):
    """Sans retour à la ligne ajouté : le format dit où vont les \\n. Un « $ » du format reste un « $ »."""
    nodes = [const("a", "i32", 7, 20, 20), const("b", "f64", 2.5, 20, 80),
             fmt("p", "Mesure %03d : ", 200, 20, "printf"), fmt("q", "%.1f $\\n", 200, 100, "printf"),
             fmt("r", "fin\\n", 200, 180, "printf")]
    wires = [wire(1, ("a", "out"), ("p", "v1")), wire(2, ("b", "out"), ("q", "v1"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out
    assert program_output(out) == ["Mesure 007 : 2.5 $", "fin"]
    cpp = generated(d)
    assert 'flrt::print_format("Mesure %03d : ", 7);' in cpp and 'flrt::print_format("%.1f $\\n", 2.5);' in cpp
    assert 'flrt::write_text("fin\\n");' in cpp
    strict(d)


def scan_line(nodes, wires, k, text, form, outs):
    """Un « Lire selon un format » sur la constante text ; chaque sortie demandée vers un « Afficher »."""
    y = 200 * k
    nodes += [const(f"t{k}", "string", text, 20, y), fmt(f"k{k}", form, 260, y, "scan")]
    wires.append(wire(f"{k}_0", (f"t{k}", "out"), (f"k{k}", "s")))
    for j, pin in enumerate(outs):
        nodes.append(show(f"o{k}_{j}", 520, y + 40 * j))
        wires.append(wire(f"{k}_{j + 1}", (f"k{k}", pin), (f"o{k}_{j}", "x")))


def test_lire_selon_un_format(tmp_path):
    nodes, wires = [], []
    scan_line(nodes, wires, 0, "  12 3.5e2 voie_7 , reste", "%d %lf %[a-z_0-9] ,", ["v1", "v2", "v3", "n", "rest"])
    scan_line(nodes, wires, 1, "0x1F 017 ff -3", "%i %i %x %u", ["v1", "v2", "v3", "v4"])
    scan_line(nodes, wires, 2, "ABCDEF", "%2c%*c%3s", ["v1", "v2", "n", "rest"])
    scan_line(nodes, wires, 3, "T=21.5;H=40", "T=%f;P=%d", ["v1", "v2", "n", "rest"])       # P ne se trouve pas : un seul lu
    scan_line(nodes, wires, 4, "nom: Banc 7, voie", "nom: %[^,], %s", ["v1", "v2", "n"])
    scan_line(nodes, wires, 5, "100%", "%d%%", ["v1", "n", "rest"])
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code == 0, out[-3000:]
    assert program_output(out) == [
        "12", "350", "voie_7", "3", " reste",
        "31", "15", "255", "-3",                          # %u lit -3 tel quel : ses 32 bits
        "AB", "DEF", "2", "",
        "21.5", "0", "1", "T=21.5;H=40"[7:],
        "Banc 7", "voie", "2",
        "100", "1", "",
    ]
    cpp = generated(d)
    assert 'scan_k0_n = flrt::scan(std::string("  12 3.5e2 voie_7 , reste"), "%d %f %[a-z_0-9] ,", scan_k0_rest, scan_k0_v1, scan_k0_v2, scan_k0_v3);' in cpp
    strict(d)


def test_formats_refuses(tmp_path):
    """Chaque faute est dite, et les conversions lues avant elle gardent leur broche et leur fil."""
    bad = [
        ("format", "%d puis %q", "« %q » n'est pas une conversion connue"),
        ("format", "%n", "« %n » n'est pas permis ici"),
        ("format", "%*d", "une largeur « * » ne se donne pas par une entrée"),
        ("printf", "%.*f", "une précision « * » ne se donne pas par une entrée"),
        ("format", "%d et %5", "le format se termine au milieu d'une conversion (« %5 »)"),
        ("scan", "%d %[abc", "le jeu « %[abc » n'est pas refermé par « ] »"),
        ("format", "%#d", "« %#d » : le drapeau # ne vaut que pour %o, %x, %X et les flottants"),
        ("format", "%05s", "« %05s » : le drapeau 0 ne vaut que pour les nombres"),
        ("printf", "%.2c", "« %.2c » : un caractère n'a pas de précision"),
        ("scan", "%-d", "« %- » n'est pas une conversion connue"),
    ]
    nodes = [const("c", "i32", 1, 20, 20)]
    wires = []
    for k, (kind, text, _) in enumerate(bad):
        nodes.append(fmt(f"b{k}", text, 200, 60 * k, kind))
    wires.append(wire(1, ("c", "out"), ("b0", "v1")))               # %d, avant la faute : sa broche existe
    d = make_project(str(tmp_path / "p"), {"Main": (nodes, wires)})
    code, out = cli("check", d)
    assert code != 0
    names = {"format": "Formater", "printf": "Afficher selon un format", "scan": "Lire selon un format"}
    for k, (kind, _, message) in enumerate(bad):
        assert f"Le format de « {names[kind]} » n'est pas valable : {message}" in out, (k, out)
    assert "n'existe pas" not in out


def test_types_des_broches(tmp_path):
    """%s attend une chaîne ; une chaîne sur %d est refusée ; la sortie d'une lecture a le type de sa conversion."""
    nodes = [const("n", "f64", 1.5, 20, 20), const("t", "string", "x", 20, 80),
             fmt("f", "%s", 200, 20), fmt("g", "%d", 200, 100),
             fmt("k", "%d %f %s", 200, 180, "scan"), node("add", "num.add", 420, 180), show("o", 560, 180)]
    wires = [wire(1, ("n", "out"), ("f", "v1")), wire(2, ("t", "out"), ("g", "v1")), wire(3, ("t", "out"), ("k", "s")),
             wire(4, ("k", "v1"), ("add", "x")), wire(5, ("k", "v2"), ("add", "y")), wire(6, ("add", "out"), ("o", "x"))]
    d = make_project(str(tmp_path / "p"), {"Main": (nodes, wires)})
    code, out = cli("check", d)
    assert code != 0
    assert out.strip().splitlines() == [
        "erreur [Main / f] : Types incompatibles sur l'entrée « %s » de « Formater » : attendu chaîne, reçu flottant (DBL).",
        "erreur [Main / g] : Types incompatibles sur l'entrée « %d » de « Formater » : attendu entier (I32), reçu chaîne.",
    ]   # rien sur « Additionner » : un entier et un flottant lus s'additionnent


def test_format_d_une_variable_et_dans_une_boucle(tmp_path):
    """Le nœud se répète dans une boucle comme un autre bloc ; ses entrées acceptent variables et tunnels."""
    from test_structures import struct
    loop = struct("l", "for", 160, 20, 340, 140, frames=[([
        fmt("f", "Voie %d : %.1f V", 40, 40, "printf"), node("m", "num.mul", 20, 100), const("k", "f64", 0.5, 20, 160),
    ], [wire(10, ("l", "i"), ("f", "v1")), wire(11, ("l", "i"), ("m", "x")), wire(12, ("k", "out"), ("m", "y")),
        wire(13, ("m", "out"), ("f", "v2"))])])
    nodes = [const("n", "i32", 3, 20, 20), loop, fmt("z", "\\n%s\\n", 160, 240, "printf"), rd("r", "nom", 20, 240)]
    wires = [wire(1, ("n", "out"), ("l", "n")), wire(2, ("r", "out"), ("z", "v1"))]
    code, out, d = run_project(tmp_path, {"Main": (nodes, wires, [var("nom", "nom", "string", "local", "fin")])})
    assert code == 0, out
    assert program_output(out) == ["Voie 0 : 0.0 VVoie 1 : 0.5 VVoie 2 : 1.0 V", "fin"]
    strict(d)
