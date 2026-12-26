"""Fichiers INI (0.31) : les fonctions ini_* de fl_files.h et les six blocs du groupe « Fichiers INI ».

Un fichier de réglages à la manière de Windows : des sections [nom], des lignes « clé = valeur », des
commentaires en début de ligne. Les fonctions sont comparées à un modèle écrit ici en Python, sur des
fichiers et des opérations tirés au hasard : ce qu'une lecture rend, et les octets du fichier après
chaque écriture ou suppression. Puis des cas choisis, lisibles, les erreurs, et les blocs dans un
programme généré.

    python3 -m pytest tests/test_fichiers_ini.py
"""
import math
import os
import random
import re

from runtime_bench import compile_bench, cpp_bytes, cpp_string, run_bench
from test_arrays import strict
from test_core import cli, make_project, node, program_output, run_project, wire
from test_fichiers import BLOCKS, CORE, decoded, program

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
[[maybe_unused]] static void put(int32_t x) { std::printf("%d\n", static_cast<int>(x)); }

// Le contenu du fichier, en hexadécimal ; « absent » s'il n'existe pas.
[[maybe_unused]] static void dump(const std::string& path)
{
    std::FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) {
        std::printf("absent\n");
        return;
    }
    int c;
    while ((c = std::fgetc(f)) != EOF) std::printf("%02x", static_cast<unsigned>(c));
    std::fclose(f);
    std::printf("\n");
}

// Ce qu'une opération lève : son code et son message, en hexadécimal ; rien si elle réussit.
#define TRY(...) do { try { __VA_ARGS__; } catch (const flrt::Error& e) { std::printf("%d ", static_cast<int>(e.code)); put(e.message); } } while (0)

int main()
{
    const char* const ici = "banc";
    (void)ici;
"""


def run_cases(tmp_path, cases, name="banc"):
    """cases : [(instructions C++, lignes attendues)] ; comme dans test_fichiers, une liste vide si
    l'instruction n'écrit rien."""
    source = BENCH_HEAD + "".join(f"    {call}\n" for call, _ in cases) + "    return 0;\n}\n"
    exe = compile_bench(tmp_path, source, name)
    code, out = run_bench(exe, cwd=str(tmp_path))
    assert code == 0, out
    expected = [(call, line) for call, lines in cases for line in lines]
    assert len(out) == len(expected), (len(out), len(expected), out[-3:])
    for (call, line), got in zip(expected, out):
        assert got == line, (call, got, line)


def hexa(s):
    return (s.encode("utf-8") if isinstance(s, str) else s).hex()


def listing(items):
    return f"{len(items)}:" + ",".join(hexa(x) for x in items)


# --- le modèle ------------------------------------------------------------------------------------

BLANKS = " \t\n\r\v\f"                        # les blancs de flrt::trimmed
HIGH_1252 = [0x20AC, 0x0081, 0x201A, 0x0192, 0x201E, 0x2026, 0x2020, 0x2021, 0x02C6, 0x2030, 0x0160, 0x2039, 0x0152, 0x008D,
             0x017D, 0x008F, 0x0090, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2013, 0x2014, 0x02DC, 0x2122, 0x0161, 0x203A,
             0x0153, 0x009D, 0x017E, 0x0178]
TRUE_WORDS = ["true", "vrai", "oui", "yes", "on", "1"]
FALSE_WORDS = ["false", "faux", "non", "no", "off", "0"]
FLOAT = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?|[+-]?(inf|infinity|nan)", re.I)
HEX_FLOAT = re.compile(r"[+-]?0[xX]([0-9a-fA-F]+\.?[0-9a-fA-F]*|\.[0-9a-fA-F]+)([pP][+-]?\d+)?")


def trim(s):
    return s.strip(BLANKS)


def fold(name):
    return trim(name).lower()


def unquote(v):
    return v[1:-1] if len(v) >= 2 and v[0] in "\"'" and v[-1] == v[0] else v


def classify(line):
    """('other',), ('comment',), ('section', nom) ou ('key', nom, valeur, début de la valeur)."""
    i = 0
    while i < len(line) and line[i] in " \t":
        i += 1
    if i == len(line):
        return ("other",)
    if line[i] in ";#":
        return ("comment",)
    if line[i] == "[":
        close = line.find("]", i + 1)
        return ("section", trim(line[i + 1:close])) if close >= 0 else ("other",)
    eq = line.find("=", i)
    if eq < 0 or not trim(line[i:eq]):
        return ("other",)
    v = eq + 1
    while v < len(line) and line[v] in " \t":
        v += 1
    return ("key", trim(line[i:eq]), trim(line[v:]), v)


def parse_i32(text):
    """flrt::parse_i32 en base 0."""
    t = text.strip(" \t\r\n")
    i, negative, sign = 0, False, False
    if t[:1] in ("+", "-"):
        sign, negative, i = True, t[0] == "-", 1
    base = 10
    if len(t) - i > 2 and t[i] == "0" and t[i + 1] in "xX":
        base, i = 16, i + 2
    elif len(t) - i > 2 and t[i] == "0" and t[i + 1] in "bB":
        base, i = 2, i + 2
    value, digit, separated = 0, False, False
    for c in t[i:]:
        if c == "_":
            if not digit:
                return None
            digit, separated = False, True
            continue
        d = int(c, 36) if c.isascii() and c.isalnum() else 99
        if d >= base:
            return None
        value = value * base + d
        if value > 0xFFFFFFFF:
            return None
        digit, separated = True, False
    if not digit or separated:
        return None
    if base == 10 or sign:
        if value > (0x80000000 if negative else 0x7FFFFFFF):
            return None
        return -value if negative else value
    return value if value <= 0x7FFFFFFF else value - (1 << 32)


def parse_value(kind, text):
    """La valeur lue (sans guillemets) selon le type attendu, ou None."""
    if kind == "string":
        return text
    if kind == "i32":
        return parse_i32(text)
    t = trim(text)
    if kind == "bool":
        return True if t.lower() in TRUE_WORDS else False if t.lower() in FALSE_WORDS else None
    if "." not in t and t.count(",") == 1:
        t = t.replace(",", ".")
    if FLOAT.fullmatch(t):
        return float(t)
    if HEX_FLOAT.fullmatch(t):
        return float.fromhex(t)
    return None


def shown(kind, x):
    """Ce que le banc écrit d'une valeur lue."""
    if kind == "string":
        return hexa(x)
    if kind == "bool":
        return "vrai" if x else "faux"
    if kind == "i32":
        return str(x)
    return "%.17g" % x if math.isfinite(x) else ("nan" if math.isnan(x) else ("inf" if x > 0 else "-inf"))


def written(kind, x):
    """La valeur telle qu'elle s'écrit ; None pour une chaîne de plusieurs lignes."""
    if kind == "string":
        if "\r" in x or "\n" in x:
            return None
        return '"' + x + '"' if x != trim(x) or unquote(x) != x else x
    if kind == "bool":
        return "true" if x else "false"
    if kind == "i32":
        return str(x)
    if math.isnan(x):
        return "nan"
    if math.isinf(x):
        return "-inf" if x < 0 else "inf"
    for digits in (15, 16, 17):
        s = "%.*g" % (digits, x)
        if float(s) == x or digits == 17:
            return s


EXPECTED = {"string": "un texte", "i32": "un entier", "f64": "un nombre", "bool": "un booléen"}


def place(section):
    return "hors section" if not trim(section) else f"de la section « {trim(section)} »"


class Ini:
    """Le fichier, comme flrt::IniText : ses lignes, sa fin de ligne, son encodage."""

    def __init__(self, data=None):
        self.exists = data is not None
        data = data or b""
        if data.startswith(b"\xef\xbb\xbf"):
            self.encoding = "utf8bom"
        elif data.startswith(b"\xff\xfe"):
            self.encoding = "utf16le"
        elif data.startswith(b"\xfe\xff"):
            self.encoding = "utf16be"
        else:
            try:
                data.decode("utf-8")
                self.encoding = "utf8"
            except UnicodeDecodeError:
                self.encoding = "ansi"
        text = decoded(data).decode("utf-8")
        lf = text.find("\n")
        self.newline = "\n" if lf < 0 else ("\r\n" if lf > 0 and text[lf - 1] == "\r" else "\n")
        self.lines = []
        i = 0
        while i < len(text):
            end = text.find("\n", i)
            end = len(text) if end < 0 else end
            stop = end - 1 if end > i and text[end - 1] == "\r" else end
            self.lines.append(text[i:stop])
            i = end + 1
        self.final = text == "" or text.endswith("\n")

    def data(self):
        text = self.newline.join(self.lines) + (self.newline if self.final and self.lines else "")
        if self.encoding == "utf8":
            return text.encode("utf-8")
        if self.encoding == "utf8bom":
            return b"\xef\xbb\xbf" + text.encode("utf-8")
        if self.encoding == "utf16le":
            return b"\xff\xfe" + text.encode("utf-16-le")
        if self.encoding == "utf16be":
            return b"\xfe\xff" + text.encode("utf-16-be")
        out = bytearray()
        for ch in text:
            cp = ord(ch)
            if cp < 0x80 or 0xA0 <= cp <= 0xFF:
                out.append(cp)
            else:
                out.append(0x80 + HIGH_1252.index(cp) if cp in HIGH_1252 else ord("?"))
        return bytes(out)

    def kinds(self):
        """Chaque ligne, avec la section où elle se trouve (en minuscules)."""
        current = ""
        for k, line in enumerate(self.lines):
            c = classify(line)
            if c[0] == "section":
                current = c[1].lower()
            yield k, current, c

    def read(self, section, key):
        for _, current, c in self.kinds():
            if c[0] == "key" and current == fold(section) and c[1].lower() == fold(key):
                return c[2]
        return None

    def region_start(self, header):
        while header > 0 and classify(self.lines[header - 1])[0] == "comment":
            header -= 1
        return header

    def write(self, section, key, text):
        ws, wk, lines = fold(section), fold(key), self.lines
        current, separator = "", None
        found_section = ws == ""
        in_first, keyed, insert_at, headed = found_section, False, len(lines), False
        for k, line in enumerate(lines):
            c = classify(line)
            if c[0] == "section":
                if not headed and ws == "":
                    insert_at = self.region_start(k)
                headed = True
                current = c[1].lower()
                in_first = current == ws and not found_section
                if in_first:
                    found_section, insert_at = True, k + 1
                continue
            if c[0] != "key":
                continue
            if separator is None:
                eq = line.find("=")
                separator = (" " if eq > 0 and line[eq - 1] in " \t" else "") + "=" + (" " if eq + 1 < len(line) and line[eq + 1] in " \t" else "")
            if current != ws:
                continue
            if c[1].lower() == wk:
                lines[k] = key_line(line[:c[3]], text)
                return
            if in_first:
                insert_at, keyed = k + 1, True
        added = key_line(trim(key) + (separator or " = "), text)
        if found_section:
            lines.insert(insert_at, added)
            if ws == "" and not keyed and insert_at + 1 < len(lines):
                lines.insert(insert_at + 1, "")
        else:
            if lines and trim(lines[-1]):
                lines.append("")
            lines += ["[" + trim(section) + "]", added]

    def sections(self):
        names, folded, headed, glob = [], [], False, False
        for _, _, c in self.kinds():
            if c[0] == "key" and not headed:
                glob = True
            if c[0] != "section":
                continue
            headed = True
            if c[1].lower() not in folded:
                folded.append(c[1].lower())
                names.append(c[1])
        return ([""] if glob and "" not in folded else []) + names

    def keys(self, section):
        keys, values, folded = [], [], []
        for _, current, c in self.kinds():
            if c[0] == "key" and current == fold(section) and c[1].lower() not in folded:
                folded.append(c[1].lower())
                keys.append(c[1])
                values.append(unquote(c[2]))
        return keys, values

    def remove_key(self, section, key):
        kept = [self.lines[k] for k, current, c in self.kinds()
                if not (c[0] == "key" and current == fold(section) and c[1].lower() == fold(key))]
        removed = len(kept) != len(self.lines)
        self.lines = kept
        return removed

    def remove_section(self, section):
        ws, lines, removed = fold(section), self.lines, False
        kind = lambda k: classify(lines[k])[0]       # noqa: E731
        blank = lambda k: not trim(lines[k])         # noqa: E731
        if ws == "":
            k = 0
            while k < len(lines) and kind(k) != "section":
                if kind(k) == "key":
                    del lines[k]
                    removed = True
                    if k < len(lines) and blank(k) and (k == 0 or blank(k - 1)):
                        del lines[k]
                else:
                    k += 1
            return removed
        k = 0
        while k < len(lines):
            c = classify(lines[k])
            if c[0] != "section" or c[1].lower() != ws:
                k += 1
                continue
            start = self.region_start(k)
            nxt = k + 1
            while nxt < len(lines) and kind(nxt) != "section":
                nxt += 1
            end = max(self.region_start(nxt), k + 1) if nxt < len(lines) else nxt
            del lines[start:end]
            removed = True
            k = start
            if k < len(lines) and blank(k) and (k == 0 or blank(k - 1)):
                del lines[k]
            if k >= len(lines):
                while lines and not trim(lines[-1]):
                    lines.pop()
        return removed


def key_line(start, value):
    return start.rstrip(BLANKS) if value == "" else start + value


# --- au hasard ------------------------------------------------------------------------------------

SECTIONS = ["Mesure", "mesure", "MESURE", " Mesure ", "Capteur", "Été", "été", "ÉTÉ", "", "Vide", "Œuvre"]
KEYS = ["gain", "Gain", "GAIN", " gain ", "voies", "nom", "Clé", "CLÉ", "actif", "x"]
VALUES = ["2.5", "2,5", "-3", "1e3", "abc", "0x10", "0b101", "1_000", "true", "Oui", "OFF", "1", "0", '"quoted"', "'single'",
          '"  spaced  "', "", "été", "1,2,3", "inf", "-0", ".5", "5.", "0x1p3", "12 V", "+7", "2147483648", "-2147483648",
          "0xFFFFFFFF", '""', "'", '"', "x = y", '" 2,5 "', "NaN", "Infinity", "1.5.2", "€ 3", "0x", "_1"]


def random_line(rng):
    r = rng.random()
    if r < 0.22:
        name = rng.choice(SECTIONS)
        return rng.choice(["", " ", "\t"]) + "[" + rng.choice(["", " "]) + name + rng.choice(["", " "]) + "]" + rng.choice(["", " ; fin", "x"])
    if r < 0.7:
        sep = rng.choice([" = ", "=", " =", "= ", "\t=\t", "  =  "])
        return rng.choice(["", "", " ", "\t"]) + rng.choice(KEYS).strip() + sep + rng.choice(VALUES) + rng.choice(["", "", " ", "\t"])
    if r < 0.82:
        return rng.choice(["; commentaire", "# autre", "   ; décalé", ";", "#=", "; [pas une section]"])
    if r < 0.94:
        return rng.choice(["", "", " ", "\t"])
    return rng.choice(["ligne sans signe", "[pas fermée", "= sans clé", "  =x", "]", "[]"])


def random_file(rng):
    lines = [random_line(rng) for _ in range(rng.randint(0, 12))]
    newline = rng.choice(["\n", "\r\n"])
    text = newline.join(lines) + (newline if lines and rng.random() < 0.8 else "")
    encoding = rng.choice(["utf8", "utf8", "utf8bom", "utf16le", "utf16be", "ansi"])
    if encoding == "utf8bom":
        return b"\xef\xbb\xbf" + text.encode("utf-8")
    if encoding == "utf16le":
        return b"\xff\xfe" + text.encode("utf-16-le")
    if encoding == "utf16be":
        return b"\xfe\xff" + text.encode("utf-16-be")
    if encoding == "ansi":
        try:
            return text.encode("cp1252")
        except UnicodeEncodeError:
            pass
    return text.encode("utf-8")


def cpp_value(kind, x):
    if kind == "string":
        return cpp_string(x)
    if kind == "bool":
        return "true" if x else "false"
    if kind == "i32":
        return f"static_cast<int32_t>({x})" if x != -(1 << 31) else "static_cast<int32_t>(-2147483647 - 1)"
    if math.isnan(x):
        return "std::nan(\"\")"
    if math.isinf(x):
        return "HUGE_VAL" if x > 0 else "-HUGE_VAL"
    return float.hex(x)


CPP_TYPE = {"string": "std::string", "i32": "int32_t", "f64": "double", "bool": "bool"}
DEFAULTS = {"string": "", "i32": -7, "f64": -0.5, "bool": False}


def random_written(rng, kind):
    if kind == "string":
        return rng.choice(["", "texte", "été", "  blancs  ", '"guillemets"', "'a'", '"', "a;b # c", "deux\nlignes", "x = y", " ", "[x]"])
    if kind == "bool":
        return rng.random() < 0.5
    if kind == "i32":
        return rng.choice([0, 1, -1, 42, 2147483647, -(1 << 31), 0x1F])
    return rng.choice([0.0, -0.0, 0.1, 2.5, 1 / 3, 1e300, 5e-324, -1234.5678, 2.0 ** 60, float("inf"), float("nan"), 100.0])


def test_les_fonctions_suivent_le_modele(tmp_path):
    rng = random.Random(31)
    cases = []
    for f in range(36):
        path = tmp_path / f"f{f}.ini"
        data = random_file(rng) if f % 6 else None           # un fichier sur six n'existe pas d'abord
        if data is not None:
            path.write_bytes(data)
        model = Ini(data)
        P = cpp_string(str(path))
        for _ in range(14):
            op = rng.choice(["read", "read", "read", "write", "write", "remove_key", "remove_section", "sections", "keys"])
            section, key = rng.choice(SECTIONS), rng.choice(KEYS)
            S, K = cpp_string(section), cpp_string(key)
            if op in ("read", "sections", "keys") and not model.exists:
                call = {"read": f"{{ bool found = false; TRY(put(flrt::ini_read<double>({P}, {S}, {K}, 0.0, found, ici))); }}",
                        "sections": f"TRY(put(flrt::ini_sections({P}, ici)));",
                        "keys": f"{{ std::vector<std::string> a, b; TRY(flrt::ini_keys({P}, {S}, a, b, ici)); }}"}[op]
                cases.append((call, ["-3 " + hexa(f"impossible de lire le fichier « {path} » : introuvable")]))
                continue
            if op == "read":
                kind = rng.choice(["string", "i32", "f64", "bool"])
                raw = model.read(section, key)
                if raw is None:
                    expected = [shown(kind, DEFAULTS[kind]), "faux"]
                else:
                    x = parse_value(kind, unquote(raw))
                    if x is None:
                        message = f"la clé « {trim(key)} » {place(section)} du fichier « {path} » vaut « {raw} », qui n'est pas {EXPECTED[kind]}"
                        expected = ["-4 " + hexa(message)]
                    else:
                        expected = [shown(kind, x), "vrai"]
                call = (f"{{ bool found = false; TRY(put(flrt::ini_read<{CPP_TYPE[kind]}>({P}, {S}, {K}, {cpp_value(kind, DEFAULTS[kind])}, found, ici)); "
                        "put(found)); }")
                cases.append((call, expected))
            elif op == "write":
                kind = rng.choice(["string", "i32", "f64", "bool"])
                x = random_written(rng, kind)
                text = written(kind, x)
                call = f"TRY(flrt::ini_write<{CPP_TYPE[kind]}>({P}, {S}, {K}, {cpp_value(kind, x)}, ici)); dump({P});"
                if text is None:
                    message = f"une valeur INI tient sur une ligne : celle de la clé « {trim(key)} » en a plusieurs"
                    cases.append((call, ["-4 " + hexa(message), model.data().hex() if model.exists else "absent"]))
                    continue
                model.write(section, key, text)
                model = Ini(model.data())         # relu à chaque bloc : un fichier vidé a perdu sa fin de ligne
                cases.append((call, [model.data().hex()]))
            elif op == "remove_key":
                removed = model.remove_key(section, key)
                model = Ini(model.data()) if removed else model
                call = f"TRY(put(flrt::ini_remove_key({P}, {S}, {K}, ici))); dump({P});"
                cases.append((call, ["vrai" if removed else "faux", model.data().hex() if model.exists else "absent"]))
            elif op == "remove_section":
                removed = model.remove_section(section)
                model = Ini(model.data()) if removed else model
                call = f"TRY(put(flrt::ini_remove_section({P}, {S}, ici))); dump({P});"
                cases.append((call, ["vrai" if removed else "faux", model.data().hex() if model.exists else "absent"]))
            elif op == "sections":
                cases.append((f"TRY(put(flrt::ini_sections({P}, ici)));", [listing(model.sections())]))
            else:
                keys, values = model.keys(section)
                cases.append((f"{{ std::vector<std::string> a, b; TRY(flrt::ini_keys({P}, {S}, a, b, ici)); put(a); put(b); }}",
                              [listing(keys), listing(values)]))
    run_cases(tmp_path, cases)


# --- cas choisis ----------------------------------------------------------------------------------

REGLAGES = (
    "; Réglages du banc 3\r\n"
    "\r\n"
    "[Mesure]\r\n"
    "gain = 2,5\r\n"
    "voies=4\r\n"
    "\r\n"
    "; La sonde\r\n"
    "[Capteur]\r\n"
    "nom = \"  PT100 \"\r\n"
    "adresse = 0x1F\r\n"
    "actif = Oui\r\n"
)


def test_lire_ecrire_et_supprimer_dans_un_fichier_de_reglages(tmp_path):
    f = tmp_path / "réglages.ini"
    f.write_bytes(b"\xef\xbb\xbf" + REGLAGES.encode("utf-8"))
    P = cpp_string(str(f))
    read = lambda typ, s, k, d: f"{{ bool t = false; put(flrt::ini_read<{typ}>({P}, \"{s}\", \"{k}\", {d}, t, ici)); put(t); }}"   # noqa: E731
    cases = [
        (read("double", "mesure", "GAIN", "1.0"), ["2.5", "vrai"]),              # majuscules et minuscules, virgule décimale
        (read("int32_t", "Mesure", "voies", "0"), ["4", "vrai"]),
        (read("int32_t", "capteur", "adresse", "0"), ["31", "vrai"]),            # hexadécimal
        (read("std::string", "Capteur", "nom", "std::string()"), [hexa("  PT100 "), "vrai"]),   # les guillemets gardent les blancs
        (read("bool", "Capteur", "actif", "false"), ["vrai", "vrai"]),
        (read("double", "Mesure", "décalage", "-1.5"), ["-1.5", "faux"]),        # absente : la valeur par défaut
        (read("double", "Absente", "gain", "7.0"), ["7", "faux"]),
        # Une clé remplacée garde sa ligne ; une nouvelle suit la dernière de sa section ; une section
        # nouvelle va à la fin. Fins de ligne CR LF et BOM restent.
        (f"flrt::ini_write<double>({P}, \"MESURE\", \"gain\", 0.1, ici);", []),
        (f"flrt::ini_write<int32_t>({P}, \"Mesure\", \"décalage\", -3, ici);", []),
        (f"flrt::ini_write<std::string>({P}, \"Opérateur\", \"nom\", \"Éloïse\", ici);", []),
        (f"flrt::ini_write<bool>({P}, \"\", \"version\", true, ici);", []),
        (f"put(flrt::read_text_file({P}, ici));", [hexa(
            "; Réglages du banc 3\r\n"
            "\r\n"
            "version = true\r\n"
            "\r\n"
            "[Mesure]\r\n"
            "gain = 0.1\r\n"
            "voies=4\r\n"
            "décalage = -3\r\n"
            "\r\n"
            "; La sonde\r\n"
            "[Capteur]\r\n"
            "nom = \"  PT100 \"\r\n"
            "adresse = 0x1F\r\n"
            "actif = Oui\r\n"
            "\r\n"
            "[Opérateur]\r\n"
            "nom = Éloïse\r\n")]),
        (f"put(flrt::ini_sections({P}, ici));", [listing(["", "Mesure", "Capteur", "Opérateur"])]),
        (f"{{ std::vector<std::string> a, b; flrt::ini_keys({P}, \"capteur\", a, b, ici); put(a); put(b); }}",
         [listing(["nom", "adresse", "actif"]), listing(["  PT100 ", "0x1F", "Oui"])]),
        # Supprimer une section emporte le commentaire écrit juste au-dessus.
        (f"put(flrt::ini_remove_section({P}, \"Capteur\", ici));", ["vrai"]),
        (f"put(flrt::ini_remove_key({P}, \"mesure\", \"VOIES\", ici));", ["vrai"]),
        (f"put(flrt::ini_remove_key({P}, \"mesure\", \"voies\", ici));", ["faux"]),
        (f"put(flrt::ini_remove_section({P}, \"\", ici));", ["vrai"]),
        (f"put(flrt::read_text_file({P}, ici));", [hexa(
            "; Réglages du banc 3\r\n"
            "\r\n"
            "[Mesure]\r\n"
            "gain = 0.1\r\n"
            "décalage = -3\r\n"
            "\r\n"
            "[Opérateur]\r\n"
            "nom = Éloïse\r\n")]),
        # Un fichier qui n'existe pas : l'écriture le crée, la suppression n'y trouve rien.
        (f"put(flrt::ini_remove_key({cpp_string(str(tmp_path / 'neuf.ini'))}, \"a\", \"b\", ici));", ["faux"]),
        (f"flrt::ini_write<std::string>({cpp_string(str(tmp_path / 'neuf.ini'))}, \"Banc\", \"chemin\", \"C:\\\\Mesures\\\\\", ici);", []),
        (f"put(flrt::read_text_file({cpp_string(str(tmp_path / 'neuf.ini'))}, ici));", [hexa("[Banc]\nchemin = C:\\Mesures\\\n")]),
    ]
    run_cases(tmp_path, cases)
    assert f.read_bytes().startswith(b"\xef\xbb\xbf; R")


def test_l_encodage_du_fichier_est_garde(tmp_path):
    """Un fichier en Windows-1252 (ce qu'écrivent LabVIEW et les anciens programmes Windows) le reste,
    comme un fichier en UTF-16 ; un caractère que Windows-1252 n'a pas y devient « ? »."""
    ansi = tmp_path / "ansi.ini"
    ansi.write_bytes("[Unité]\nnom=µV\n".encode("cp1252"))
    utf16 = tmp_path / "utf16.ini"
    utf16.write_bytes(b"\xff\xfe" + "[Été]\r\nx = 1\r\n".encode("utf-16-le"))
    A, U = cpp_string(str(ansi)), cpp_string(str(utf16))
    cases = [
        (f"flrt::ini_write<std::string>({A}, \"unité\", \"symbole\", \"€ — Ω\", ici);", []),
        (f"flrt::ini_write<double>({U}, \"été\", \"y\", 2.5, ici);", []),
        (f"{{ bool t = false; put(flrt::ini_read<std::string>({A}, \"Unité\", \"symbole\", std::string(), t, ici)); }}", [hexa("€ — ?")]),
    ]
    run_cases(tmp_path, cases)
    assert ansi.read_bytes() == "[Unité]\nnom=µV\nsymbole=€ — ?\n".encode("cp1252")
    assert utf16.read_bytes() == b"\xff\xfe" + "[Été]\r\nx = 1\r\ny = 2.5\r\n".encode("utf-16-le")


def test_les_erreurs(tmp_path):
    d = tmp_path / "d"
    os.makedirs(d)
    f = d / "a.ini"
    f.write_text("[s]\nn = douze\n", encoding="utf-8")
    P, absent = cpp_string(str(f)), d / "absent.ini"
    cases = [
        (f"{{ bool t; TRY(flrt::ini_read<int32_t>({P}, \"S\", \"N\", 0, t, ici)); }}",
         ["-4 " + hexa(f"la clé « N » de la section « S » du fichier « {f} » vaut « douze », qui n'est pas un entier")]),
        (f"{{ bool t; TRY(flrt::ini_read<bool>({P}, \"s\", \"n\", false, t, ici)); }}",
         ["-4 " + hexa(f"la clé « n » de la section « s » du fichier « {f} » vaut « douze », qui n'est pas un booléen")]),
        (f"{{ bool t; TRY(flrt::ini_read<double>({cpp_string(str(absent))}, \"s\", \"n\", 0.0, t, ici)); }}",
         ["-3 " + hexa(f"impossible de lire le fichier « {absent} » : introuvable")]),
        (f"{{ bool t; TRY(flrt::ini_read<double>({cpp_string(str(d))}, \"s\", \"n\", 0.0, t, ici)); }}",
         ["-3 " + hexa(f"impossible de lire le fichier « {d} » : c'est un dossier")]),
        (f"TRY(flrt::ini_write<int32_t>({cpp_string(str(d / 'rien' / 'b.ini'))}, \"s\", \"n\", 1, ici));",
         ["-3 " + hexa(f"impossible d'écrire le fichier « {d / 'rien' / 'b.ini'} » : introuvable")]),
        (f"TRY(flrt::ini_write<int32_t>({P}, \"s\", \"  \", 1, ici));", ["-4 " + hexa("la clé INI est vide")]),
        (f"TRY(flrt::ini_write<int32_t>({P}, \"s\", \"a=b\", 1, ici));",
         ["-4 " + hexa("nom de clé INI incorrect : « a=b » (ni « = » ni retour à la ligne, ni « [ », « ; » ou « # » au début)")]),
        (f"TRY(flrt::ini_write<int32_t>({P}, \"s\", \";n\", 1, ici));",
         ["-4 " + hexa("nom de clé INI incorrect : « ;n » (ni « = » ni retour à la ligne, ni « [ », « ; » ou « # » au début)")]),
        (f"TRY(flrt::ini_write<int32_t>({P}, \"a]b\", \"n\", 1, ici));",
         ["-4 " + hexa("nom de section INI incorrect : « a]b » (ni « ] » ni retour à la ligne)")]),
        (f"TRY(flrt::ini_remove_section({P}, \"a\\nb\", ici));",
         ["-4 " + hexa("nom de section INI incorrect : « a\nb » (ni « ] » ni retour à la ligne)")]),
        (f"TRY(flrt::ini_write<std::string>({P}, \"s\", \"n\", \"un\\r\\ndeux\", ici));",
         ["-4 " + hexa("une valeur INI tient sur une ligne : celle de la clé « n » en a plusieurs")]),
    ]
    run_cases(tmp_path, cases)
    assert f.read_text(encoding="utf-8") == "[s]\nn = douze\n"      # rien n'a été écrit


# --- les blocs ------------------------------------------------------------------------------------

def test_le_groupe_fichiers_ini():
    blocks = [b for b in CORE["blocks"] if b.get("group") == "Fichiers INI"]
    assert [b["id"] for b in blocks] == ["ini.read", "ini.write", "ini.sections", "ini.keys", "ini.remove_key", "ini.remove_section"]
    assert all(b["category"] == "Fichiers" and b["includes"] == ['"fl_files.h"'] for b in blocks)
    assert [b["id"] for b in CORE["blocks"] if b.get("scalar")] == ["ini.read", "ini.write"]


def test_les_blocs_dans_un_programme(tmp_path):
    work = tmp_path / "travail"
    os.makedirs(work)
    S = lambda v: ("string", str(v))    # noqa: E731
    f = work / "banc é.ini"
    f.write_text("; banc\n[Mesure]\ngain = 2,5\nvoies = 4\nactif = oui\nnom = PT100\n", encoding="utf-8")
    rows = [
        ("ini.read", {"p": S(f), "section": S("mesure"), "key": S("gain"), "fallback": ("f64", 1)}),
        ("ini.read", {"p": S(f), "section": S("Mesure"), "key": S("VOIES"), "fallback": ("i32", 0)}),
        ("ini.read", {"p": S(f), "section": S("Mesure"), "key": S("actif"), "fallback": ("bool", False)}),
        ("ini.read", {"p": S(f), "section": S("Mesure"), "key": S("nom"), "fallback": ("string", "?")}),
        ("ini.read", {"p": S(f), "section": S("Mesure"), "key": S("absente"), "fallback": ("f64", -1)}),
        ("ini.write", {"p": S(f), "section": S("Mesure"), "key": S("gain"), "value": ("f64", 0.25)}),
        ("ini.write", {"p": S(f), "section": S("Réglage"), "key": S("seuil"), "value": ("i32", 12)}),
        ("ini.sections", {"p": S(f)}),
        ("ini.keys", {"p": S(f), "section": S("mesure")}),
        ("ini.remove_key", {"p": S(f), "section": S("mesure"), "key": S("nom")}),
        ("ini.remove_section", {"p": S(f), "section": S("Réglage")}),
    ]
    code, out, d = run_project(tmp_path, {"Main": program(rows)})
    assert code == 0, out
    assert program_output(out) == [
        "2.5", "true", "4", "true", "true", "true", "PT100", "true", "-1", "false",
        str(f), str(f),
        '["Mesure", "Réglage"]',
        '["gain", "voies", "actif", "nom"]', '["0.25", "4", "oui", "PT100"]',
        "true", "true",
    ]
    assert f.read_text(encoding="utf-8") == "; banc\n[Mesure]\ngain = 0.25\nvoies = 4\nactif = oui\n"
    strict(d)


def test_la_valeur_par_defaut_donne_le_type(tmp_path):
    """La sortie « valeur » prend le type de « par défaut » ; un tableau, un complexe ou une matrice
    n'y sont pas admis, ni sur l'entrée « valeur » de l'écriture."""
    def reader(k, block, value_pin, source):
        return [node(f"n{k}", block, 200, 20 * k)], [wire(10 * k + j, ("n1", "out"), (f"n{k}", pin)) for j, pin in enumerate(["p", "section", "key"])] + [
            wire(10 * k + 9, (source, "out"), (f"n{k}", value_pin))]

    constants = [node("n1", "const.string", 0, 0, value="a.ini"), node("n2", "const.f64_array", 0, 40, value=[1, 2]),
                 node("n3", "const.c64", 0, 80, value=[1, 2]), node("n4", "const.i32", 0, 120, value=3),
                 node("n5", "const.string", 0, 160, value="")]
    nodes, wires = list(constants), []
    for k, block, pin, source in [(6, "ini.read", "fallback", "n2"), (7, "ini.write", "value", "n3")]:
        n, w = reader(k, block, pin, source)
        nodes += n
        wires += w
    d = make_project(str(tmp_path / "refus"), {"Main": (nodes, wires)})
    code, out = cli("check", d)
    assert code == 1
    assert ("Types incompatibles sur l'entrée « par défaut » de « Lire une clé INI » : attendu une chaîne, un flottant, un entier ou un booléen, "
            "reçu tableau de flottants (DBL).") in out
    assert ("Types incompatibles sur l'entrée « valeur » de « Écrire une clé INI » : attendu une chaîne, un flottant, un entier ou un booléen, "
            "reçu complexe (CDB).") in out

    nodes, wires = list(constants), []
    for k, block, pin, source in [(6, "ini.read", "fallback", "n4"), (7, "ini.read", "fallback", "n5"), (8, "ini.write", "value", "n4")]:
        n, w = reader(k, block, pin, source)
        nodes += n
        wires += w
    d = make_project(str(tmp_path / "admis"), {"Main": (nodes, wires)})
    code, out = cli("gen", d)
    assert code == 0, out
    with open(os.path.join(d, "build", "gen", "vi_Main.cpp"), encoding="utf-8") as fh:
        cpp = fh.read()
    assert "flrt::ini_read<int32_t>(" in cpp and "flrt::ini_read<std::string>(" in cpp and "flrt::ini_write<int32_t>(" in cpp
    strict(d)
