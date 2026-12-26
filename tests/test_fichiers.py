"""Chemins, fichiers texte et dossiers (0.11) : fl_files.h et les blocs de la famille Fichiers.

Les fichiers se lisent en UTF-8, en UTF-16 s'ils commencent par l'indiquer, ou en Windows-1252 s'ils
ne sont pas de l'UTF-8 valide ; un chemin est une chaîne UTF-8, accents compris. Une opération qui
échoue lève une erreur de code -3, au message en français. La variante Windows du code est compilée
ici contre des doublures des fonctions de Windows.

    python3 -m pytest tests/test_fichiers.py
"""
import json
import os
import random
import re
import shutil

from harness import ROOT
from runtime_bench import compile_bench, cpp_bytes, cpp_string, run_bench
from test_arrays import strict
from test_core import cli, node, program_output, run_project, wire
from test_variables import const, show

BENCH_HEAD = r"""
#include <cstdio>
#include <string>
#include <vector>
#include "fl_files.h"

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
[[maybe_unused]] static void put(bool x) { std::printf("%s\n", x ? "vrai" : "faux"); }
[[maybe_unused]] static void put(double x) { std::printf("%.17g\n", x); }

// Ce qu'une opération lève : son code et son message ; « ok » si elle réussit.
#define TRY(...) do { try { __VA_ARGS__; std::printf("ok\n"); } catch (const flrt::Error& e) { std::printf("%d %s\n", static_cast<int>(e.code), e.message.c_str()); } } while (0)

int main()
{
    const char* const ici = "banc";
    (void)ici;
"""


def hexa(s):
    return (s.encode("utf-8") if isinstance(s, str) else s).hex()


def listing(items):
    return f"{len(items)}:" + ",".join(hexa(x) for x in items)


def run_cases(tmp_path, cases, name="banc", cwd=None, env=None, exe_dir=None):
    """cases : [(instruction C++, lignes attendues séparées par \\n, ou None si elle n'écrit rien)].
    exe_dir : où placer l'exécutable."""
    source = BENCH_HEAD + "".join(f"    {call};\n" for call, _ in cases) + "    return 0;\n}\n"
    exe = compile_bench(tmp_path, source, name)
    if exe_dir:
        os.makedirs(exe_dir, exist_ok=True)
        exe = shutil.copy(exe, os.path.join(exe_dir, name))
    code, out = run_bench(exe, cwd=cwd or str(tmp_path), env=env)
    assert code == 0, out
    expected = [(call, line) for call, lines in cases if lines is not None for line in lines.split("\n")]
    assert len(out) == len(expected), out
    for (call, line), got in zip(expected, out):
        assert got == line, (call, got, line)


# --- modèles en Python ------------------------------------------------------------------------------

def windows_1252(data):
    out = []
    for b in data:
        try:
            out.append(bytes([b]).decode("cp1252"))
        except UnicodeDecodeError:          # les cinq octets non attribués : le caractère de même code
            out.append(chr(b))
    return "".join(out)


def utf16(data, little):
    out, i = [], 0
    while i + 1 < len(data):
        u = data[i] | (data[i + 1] << 8) if little else (data[i] << 8) | data[i + 1]
        if 0xD800 <= u <= 0xDBFF and i + 3 < len(data):
            v = data[i + 2] | (data[i + 3] << 8) if little else (data[i + 2] << 8) | data[i + 3]
            if 0xDC00 <= v <= 0xDFFF:
                out.append(chr(0x10000 + ((u - 0xD800) << 10) + (v - 0xDC00)))
                i += 4
                continue
        out.append("�" if 0xD800 <= u <= 0xDFFF else chr(u))
        i += 2
    return "".join(out)


def decoded(data):
    """Le texte que flrt::decoded_text tire des octets d'un fichier, en octets UTF-8."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:]
    if data.startswith(b"\xff\xfe"):
        return utf16(data[2:], True).encode("utf-8")
    if data.startswith(b"\xfe\xff"):
        return utf16(data[2:], False).encode("utf-8")
    try:
        data.decode("utf-8")
        return data
    except UnicodeDecodeError:
        return windows_1252(data).encode("utf-8")


def lines_of(data):
    out, i = [], 0
    while i < len(data):
        end = data.find(b"\n", i)
        end = len(data) if end < 0 else end
        stop = end - 1 if end > i and data[end - 1:end] == b"\r" else end
        out.append(data[i:stop])
        i = end + 1
    return out


def wildcard(name, pattern):
    regex = "".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in pattern.lower())
    return re.fullmatch(regex, name.lower(), re.S) is not None


# --- lecture --------------------------------------------------------------------------------------

def test_lecture_des_encodages(tmp_path):
    rng = random.Random(5)
    samples = [
        "Température : 21,5 °C\r\nTension : 3,3 V\n".encode("utf-8"),
        b"\xef\xbb\xbfU;I\n1,5;2\n",                                              # UTF-8 avec BOM (Excel, « CSV UTF-8 »)
        b"\xff\xfe" + "été 😀\r\nfin".encode("utf-16-le"),                         # PowerShell 5
        b"\xfe\xff" + "Ωmega\n".encode("utf-16-be"),
        b"\xff\xfe" + b"\x00\xd8a\x00" + b"z",                                    # moitié de paire isolée, octet de trop
        "Résultat;Unité\nÉcart;µV\n€ ‰\n".encode("cp1252"),                       # Excel, « CSV (séparateur : point-virgule) »
        bytes(range(0x80, 0x100)),                                                # tout Windows-1252, non attribués compris
        b"", b"\n", b"\n\n", b"a\r\n\r\nb", b"sans fin de ligne", b"\r",
    ]
    for _ in range(60):
        samples.append(bytes(rng.choice(b"ab\r\n\xc3\xa9\xe2\x82\xac\xf0\x9f\x98\x80\xed\xa0\xc0\xff") for _ in range(rng.randint(0, 12))))
    cases = []
    for k, data in enumerate(samples):
        path = tmp_path / f"f{k}.txt"
        path.write_bytes(data)
        text = decoded(data)
        cases.append((f"put(flrt::read_text_file({cpp_string(str(path))}, ici))", text.hex()))
        cases.append((f"put(flrt::read_lines({cpp_string(str(path))}, ici))", f"{len(lines_of(text))}:" + ",".join(x.hex() for x in lines_of(text))))
    # L'UTF-8 valide, comme Python le décode : ni séquence trop longue, ni moitié de paire, rien au-delà de U+10FFFF.
    for _ in range(400):
        data = bytes(rng.choice([0x41, 0x80, 0x8F, 0x90, 0x9F, 0xA0, 0xBF, 0xC0, 0xC1, 0xC2, 0xDF, 0xE0, 0xE1, 0xED, 0xEE, 0xF0, 0xF4, 0xF5, 0xFF])
                     for _ in range(rng.randint(0, 6)))
        try:
            data.decode("utf-8")
            valid = True
        except UnicodeDecodeError:
            valid = False
        cases.append((f"put(flrt::valid_utf8({cpp_bytes(data)}))", "vrai" if valid else "faux"))
    # Motifs de noms de fichier.
    names = ["mesures.csv", "Mesures.CSV", "été.txt", "ÉTÉ.TXT", "a", "", "log_2026-12-10.txt", "x.csv.bak", "?", "*"]
    patterns = ["*", "*.csv", "*.CSV", "été*", "É?É.*", "?", "*.*", "log_????-??-??.txt", "*.csv*", "", "a*b", "**", "*?"]
    for name in names:
        for pattern in patterns:
            cases.append((f"put(flrt::wildcard_match({cpp_string(name)}, {cpp_string(pattern)}))", "vrai" if wildcard(name, pattern) else "faux"))
    run_cases(tmp_path, cases)


# --- dossiers, fichiers et chemins ----------------------------------------------------------------

def test_operations_sur_les_dossiers_et_les_fichiers(tmp_path):
    d = tmp_path / "données"
    f = d / "mesures é.csv"
    S = lambda p: cpp_string(str(p))    # noqa: E731
    cases = [
        (f"flrt::make_folder({S(d / 'sous' / 'plus bas')}, ici)", None),
        (f"flrt::make_folder({S(d / 'sous')}, ici)", None),              # existe déjà : rien
        (f"flrt::write_text_file({S(f)}, \"U;I\\n\", true, ici)", None),
        (f"flrt::append_to_file({S(f)}, \"1,5;2\", true, ici)", None),
        (f"flrt::append_to_file({S(f)}, \"3;4\", false, ici)", None),
        (f"put(flrt::read_text_file({S(f)}, ici))", hexa("U;I\n1,5;2\n3;4")),
        (f"put(flrt::file_size({S(f)}, ici))", str(3 + len("U;I\n1,5;2\n3;4"))),     # le BOM compte
        (f"flrt::write_lines({S(d / 'lignes.txt')}, std::vector<double>{{1.5, 2}}, false, ici)", None),
        (f"put(flrt::read_text_file({S(d / 'lignes.txt')}, ici))", hexa("1.5\n2\n")),
        (f"flrt::write_lines({S(d / 'vide.txt')}, std::vector<std::string>{{}}, false, ici)", None),
        (f"put(flrt::file_size({S(d / 'vide.txt')}, ici))", "0"),
        (f"{{ bool a, b; flrt::path_exists({S(f)}, a, b); put(a); put(b); }}", "vrai\nfaux"),
        (f"{{ bool a, b; flrt::path_exists({S(d)}, a, b); put(a); put(b); }}", "faux\nvrai"),
        (f"{{ bool a, b; flrt::path_exists({S(d / 'rien')}, a, b); put(a); put(b); }}", "faux\nfaux"),
        # Copie : dans un dossier, sous le même nom ; puis par-dessus, si on le demande.
        (f"put(flrt::copy_file({S(f)}, {S(d / 'sous')}, false, ici))", hexa(str(d / "sous" / "mesures é.csv"))),
        (f"put(flrt::copy_file({S(f)}, {S(d / 'sous')}, true, ici))", hexa(str(d / "sous" / "mesures é.csv"))),
        (f"put(flrt::copy_file({S(f)}, {S(d / 'copie.csv')}, false, ici))", hexa(str(d / "copie.csv"))),
        (f"put(flrt::move_path({S(d / 'copie.csv')}, {S(d / 'Zèbre.TXT')}, ici))", hexa(str(d / "Zèbre.TXT"))),
        (f"put(flrt::move_path({S(d / 'sous' / 'mesures é.csv')}, {S(d / 'sous' / 'plus bas')}, ici))",
         hexa(str(d / "sous" / "plus bas" / "mesures é.csv"))),
        (f"put(flrt::move_path({S(d / 'sous' / 'plus bas')}, {S(d / 'bas')}, ici))", hexa(str(d / "bas"))),   # un dossier
        # Liste triée sans distinguer majuscules et minuscules ; motifs séparés par des points-virgules.
        (f"{{ std::vector<std::string> a, b; flrt::list_folder({S(d)}, \"*\", a, b, ici); put(a); put(b); }}",
         listing(["lignes.txt", "mesures é.csv", "vide.txt", "Zèbre.TXT"]) + "\n" + listing(["bas", "sous"])),
        (f"{{ std::vector<std::string> a, b; flrt::list_folder({S(d)}, \" *.CSV ; *.txt \", a, b, ici); put(a); put(b); }}",
         listing(["lignes.txt", "mesures é.csv", "vide.txt", "Zèbre.TXT"]) + "\n" + listing([])),
        (f"{{ std::vector<std::string> a, b; flrt::list_folder({S(d)}, \"\", a, b, ici); put(a); put(b); }}",
         listing(["lignes.txt", "mesures é.csv", "vide.txt", "Zèbre.TXT"]) + "\n" + listing(["bas", "sous"])),
        (f"{{ std::vector<std::string> a, b; flrt::list_folder({S(d / 'sous')}, \"*\", a, b, ici); put(a); put(b); }}", "0:\n0:"),
        # Suppression : un fichier, un dossier vide ; rien à supprimer : faux.
        (f"put(flrt::remove_path({S(d / 'vide.txt')}, ici))", "vrai"),
        (f"put(flrt::remove_path({S(d / 'vide.txt')}, ici))", "faux"),
        (f"put(flrt::remove_path({S(d / 'sous')}, ici))", "vrai"),
        # Chemins.
        (f"put(flrt::path_join({{std::string(\"a\"), std::string(), std::string(\"b\"), std::string(\"c.txt\")}}))", hexa("a/b/c.txt")),
        (f"put(flrt::path_join({{std::string(\"a\"), std::string(\"/abs\"), std::string(\"x\")}}))", hexa("/abs/x")),
        (f"{{ std::string a, b, c, e; flrt::path_split({S(f)}, a, b, c, e); put(a); put(b); put(c); put(e); }}",
         "\n".join(hexa(x) for x in [str(d), "mesures é.csv", "mesures é", ".csv"])),
        ("{ std::string a, b, c, e; flrt::path_split(\"archive.tar.gz\", a, b, c, e); put(a); put(b); put(c); put(e); }",
         "\n".join(hexa(x) for x in ["", "archive.tar.gz", "archive.tar", ".gz"])),
        (f"put(flrt::with_extension({S(f)}, \"txt\"))", hexa(str(d / "mesures é.txt"))),
        (f"put(flrt::with_extension({S(f)}, \".log\"))", hexa(str(d / "mesures é.log"))),
        (f"put(flrt::with_extension({S(f)}, \"\"))", hexa(str(d / "mesures é"))),
        ("put(flrt::absolute_path(\"données/./sous/../x.txt\", ici))", hexa(str(tmp_path / "données" / "x.txt"))),
        ("put(flrt::current_folder(ici))", hexa(str(tmp_path))),
        ("put(flrt::temporary_folder(ici))", hexa(str(tmp_path / "temp"))),
        ("put(flrt::home_folder(ici))", hexa("/home/quelqu'un")),
        ("put(flrt::executable_folder(ici))", hexa(str(tmp_path / "P" / "build" / "bin"))),
        ("put(flrt::project_folder(ici))", hexa(str(tmp_path / "P"))),
    ]
    os.makedirs(tmp_path / "temp")
    env = dict(os.environ, TMPDIR=str(tmp_path / "temp") + "/", HOME="/home/quelqu'un")
    run_cases(tmp_path, cases, cwd=str(tmp_path), env=env, exe_dir=str(tmp_path / "P" / "build" / "bin"))
    assert (d / "mesures é.csv").read_bytes() == b"\xef\xbb\xbfU;I\n1,5;2\n3;4"
    assert sorted(os.listdir(d)) == ["Zèbre.TXT", "bas", "lignes.txt", "mesures é.csv"]
    assert os.listdir(d / "bas") == ["mesures é.csv"]


def test_ailleurs_que_dans_build_bin_le_projet_est_le_dossier_de_l_executable(tmp_path):
    cases = [("put(flrt::project_folder(ici))", hexa(str(tmp_path / "outils"))),
             ("put(flrt::executable_folder(ici))", hexa(str(tmp_path / "outils")))]
    run_cases(tmp_path, cases, exe_dir=str(tmp_path / "outils"))


def test_les_echecs_levent_une_erreur_au_message_en_francais(tmp_path):
    d = tmp_path / "d"
    os.makedirs(d / "plein")
    (d / "plein" / "x").write_text("x")
    (d / "a.txt").write_text("a")
    (d / "b.txt").write_text("b")
    S = lambda p: cpp_string(str(p))    # noqa: E731
    absent = d / "absent"
    cases = [
        (f"TRY(flrt::read_text_file({S(absent / 'f.txt')}, ici))", f"-3 impossible de lire le fichier « {absent / 'f.txt'} » : introuvable"),
        (f"TRY(flrt::read_text_file({S(d)}, ici))", f"-3 impossible de lire le fichier « {d} » : c'est un dossier"),
        (f"TRY(flrt::write_text_file({S(absent / 'f.txt')}, \"x\", false, ici))",
         f"-3 impossible d'écrire le fichier « {absent / 'f.txt'} » : introuvable"),
        (f"TRY(flrt::write_text_file({S(d)}, \"x\", false, ici))", f"-3 impossible d'écrire le fichier « {d} » : c'est un dossier"),
        (f"TRY(flrt::append_to_file({S(absent / 'f.txt')}, \"x\", true, ici))",
         f"-3 impossible d'ajouter au fichier « {absent / 'f.txt'} » : introuvable"),
        (f"TRY(flrt::copy_file({S(absent)}, {S(d / 'c.txt')}, false, ici))", f"-3 impossible de copier le fichier « {absent} » : introuvable"),
        (f"TRY(flrt::copy_file({S(d / 'plein')}, {S(d / 'c')}, false, ici))", f"-3 impossible de copier le fichier « {d / 'plein'} » : c'est un dossier"),
        (f"TRY(flrt::copy_file({S(d / 'a.txt')}, {S(d / 'b.txt')}, false, ici))", f"-3 impossible de copier vers « {d / 'b.txt'} » : il existe déjà"),
        (f"TRY(flrt::copy_file({S(d / 'a.txt')}, {S(d / 'a.txt')}, true, ici))", f"-3 copie impossible : « {d / 'a.txt'} » est déjà ce fichier"),
        (f"TRY(flrt::copy_file({S(d / 'a.txt')}, {S(absent / 'c.txt')}, false, ici))",
         f"-3 impossible de copier vers « {absent / 'c.txt'} » : introuvable"),
        (f"TRY(flrt::move_path({S(absent)}, {S(d / 'c')}, ici))", f"-3 impossible de déplacer « {absent} » : introuvable"),
        (f"TRY(flrt::move_path({S(d / 'a.txt')}, {S(d / 'b.txt')}, ici))", f"-3 impossible de déplacer vers « {d / 'b.txt'} » : il existe déjà"),
        (f"TRY(flrt::remove_path({S(d / 'plein')}, ici))", f"-3 impossible de supprimer « {d / 'plein'} » : le dossier n'est pas vide"),
        (f"{{ std::vector<std::string> a, b; TRY(flrt::list_folder({S(absent)}, \"*\", a, b, ici)); }}",
         f"-3 impossible de lister le dossier « {absent} » : introuvable"),
        (f"TRY(flrt::file_size({S(d / 'plein')}, ici))", f"-3 impossible de lire la taille de « {d / 'plein'} » : c'est un dossier"),
        (f"TRY(flrt::file_size({S(absent)}, ici))", f"-3 impossible de lire la taille de « {absent} » : introuvable"),
        (f"TRY(flrt::make_folder({S(d / 'a.txt')}, ici))", f"-3 impossible de créer le dossier « {d / 'a.txt'} » : un fichier porte déjà ce nom"),
        (f"TRY(flrt::make_folder({S(d / 'a.txt' / 'sous')}, ici))",
         f"-3 impossible de créer le dossier « {d / 'a.txt' / 'sous'} » : un élément du chemin n'est pas un dossier"),
        ("TRY(flrt::home_folder(ici))", "-3 dossier personnel introuvable : la variable d'environnement HOME n'est pas définie"),
    ]
    env = {k: v for k, v in os.environ.items() if k != "HOME"}
    run_cases(tmp_path, cases, env=env)
    assert (d / "b.txt").read_text() == "b"       # rien n'a été remplacé
    assert (d / "a.txt").read_text() == "a"


# --- les blocs, dans un programme généré ----------------------------------------------------------

with open(os.path.join(ROOT, "resources", "core.blocks.json"), encoding="utf-8") as fh:
    CORE = json.load(fh)
    BLOCKS = {b["id"]: b for b in CORE["blocks"]}


def program(rows):
    """Chaque ligne : (bloc, {entrée: (type, valeur)}, props) ; les blocs agissent de haut en bas,
    puis leurs sorties sont affichées dans le même ordre."""
    nodes, wires = [], []
    k = 0
    for row, (block, inputs, *props) in enumerate(rows):
        k += 20
        y = 20 + 110 * row
        for j, (pin, (typ, value)) in enumerate(inputs.items()):
            nodes.append(const(f"n{k + j + 1}", typ, value, 20, y + 20 * j))
            wires.append(wire(k + j + 1, (f"n{k + j + 1}", "out"), (f"n{k}", pin)))
        nodes.append(node(f"n{k}", block, 250, y, **(props[0] if props else {})))
        for j, out in enumerate(BLOCKS[block]["outputs"]):
            nodes.append(show(f"n{k + 10 + j}", 450, y + 20 * j))
            wires.append(wire(k + 10 + j, (f"n{k}", out["id"]), (f"n{k + 10 + j}", "x")))
    return nodes, wires


def test_chaque_bloc_dans_un_programme(tmp_path):
    work = tmp_path / "travail"
    os.makedirs(work)
    S = lambda v: ("string", str(v))    # noqa: E731
    B = lambda v: ("bool", v)           # noqa: E731
    data = work / "données"
    f = data / "journal é.csv"
    rows = [
        ("path.project", {}), ("path.exe", {}),
        ("path.join", {"a": S(work), "b": S("données"), "b2": S("journal é.csv")}, {"repeat": 2}),
        ("file.mkdir", {"p": S(data / "archive")}),
        ("file.write", {"p": S(f), "text": S("t;U\n"), "bom": B(True)}),
        ("file.append", {"p": S(f), "text": S("0;1,5")}),
        ("file.append", {"p": S(f), "text": S("1;1,6"), "line": B(False)}),
        ("file.read", {"p": S(f)}), ("file.read_lines", {"p": S(f)}), ("file.size", {"p": S(f)}),
        ("file.exists", {"p": S(f)}),
        ("file.copy", {"from": S(f), "to": S(data / "archive")}),
        ("file.copy", {"from": S(f), "to": S(data / "archive"), "replace": B(True)}),
        ("file.move", {"from": S(data / "archive" / "journal é.csv"), "to": S(data / "ancien.csv")}),
        ("file.list", {"p": S(data), "pattern": S("*.CSV")}),
        ("file.delete", {"p": S(data / "ancien.csv")}),
        ("file.write_lines", {"p": S(work / "lignes.txt"), "lines": ("string_array", ["un", "deux"])}),
        ("path.split", {"p": S(f)}), ("path.with_ext", {"p": S(f), "ext": S("txt")}),
        ("path.absolute", {"p": S(data / ".." / "x")}),
    ]
    code, out, d = run_project(tmp_path, {"Main": program(rows)})
    assert code == 0, out
    assert program_output(out) == [
        d, os.path.join(d, "build", "bin"), str(f),
        str(data / "archive"), str(f), str(f), str(f),
        "t;U", "0;1,5", "1;1,6",                                     # le texte lu, affiché : trois lignes
        '["t;U", "0;1,5", "1;1,6"]', str(3 + len("t;U\n0;1,5\n1;1,6".encode())),
        "true", "false",
        str(data / "archive" / "journal é.csv"), str(data / "archive" / "journal é.csv"), str(data / "ancien.csv"),
        '["ancien.csv", "journal é.csv"]', "[]",
        "true", str(work / "lignes.txt"),
        str(data), "journal é.csv", "journal é", ".csv", str(data / "journal é.txt"),
        str(work / "x"),
    ]
    assert f.read_bytes() == "\ufefft;U\n0;1,5\n1;1,6".encode("utf-8")
    assert (work / "lignes.txt").read_text(encoding="utf-8") == "un\ndeux\n"
    assert sorted(os.listdir(data)) == ["archive", "journal é.csv"]
    strict(d)


def test_la_famille_fichiers():
    cats = CORE["categories"]
    assert cats.index("Fichiers") == cats.index("Système") + 1 == cats.index("Console") + 2   # la famille Système entre les deux (0.48)
    blocks = [b for b in CORE["blocks"] if b["category"] == "Fichiers"]
    assert len(blocks) == 38
    assert [b["group"] for b in blocks] == (["Chemins"] * 9 + ["Lire et écrire"] * 5 + ["Dossiers et fichiers"] * 7 + ["Fichiers INI"] * 6   # INI : 0.31
                                            + ["Fichiers JSON"] * 5 + ["Texte JSON"] * 6)                                                  # JSON : 0.32
    for b in blocks:
        assert b.get("includes") == ['"fl_json.h"' if b["id"].startswith("json.") else '"fl_files.h"'], b["id"]


def test_exemple_du_journal_de_mesures(tmp_path):
    """DemoJournal : un journal CSV horodaté, écrit dans le dossier du projet, puis relu."""
    d = tmp_path / "DemoJournal"
    shutil.copytree(os.path.join(ROOT, "examples", "DemoJournal"), d)
    code, out = cli("run", str(d))
    assert code == 0, out
    lines = program_output(out)
    assert lines[0] == "horodatage;voie;tension (V);état"
    stamps = []
    for k, line in enumerate(lines[1:6]):
        m = re.fullmatch(rf"(\d{{4}}-\d\d-\d\d \d\d:\d\d:(\d\d\.\d{{3}}));{k + 1};3,{25 + 2 * k};0x{0x80 | (1 << k):02X}", line)
        assert m, line
        stamps.append(line.split(";")[0])
    assert stamps == sorted(stamps)
    assert lines[6:] == [f"journal = {d / 'mesures' / 'journal.csv'}", "lignes lues = 6", "dernière tension (V) = 3.33"]
    data = (d / "mesures" / "journal.csv").read_bytes()
    assert data.startswith("\ufeffhorodatage;voie;tension (V);état\n".encode("utf-8")) and data.count(b"\n") == 6
    strict(str(d))
    # Une autre fois, avec trois mesures, données en hexadécimal : le journal repart de zéro.
    code, out = cli("run", str(d), "--", "--mesures=0x3")
    assert code == 0, out
    assert program_output(out)[-2:] == ["lignes lues = 4", "dernière tension (V) = 3.29"]
