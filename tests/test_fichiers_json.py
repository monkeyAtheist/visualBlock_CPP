"""JSON (0.32) : fl_json.h et les onze blocs des groupes « Fichiers JSON » et « Texte JSON ».

Les fonctions sont comparées à un modèle écrit ici en Python, qui suit le même algorithme, sur des documents,
des emplacements et des opérations tirés au hasard : la valeur lue, et le texte exact après chaque écriture
ou chaque retrait. Le modèle est lui-même contrôlé par le module json de Python : un texte qu'il accepte est
du JSON, et ce que donne une écriture ou un retrait se relit comme le même changement fait sur les valeurs.
Puis des cas choisis, les erreurs, les encodages d'un fichier, et les blocs dans un programme généré.

    python3 -m pytest tests/test_fichiers_json.py
"""
import json
import math
import os
import random

from runtime_bench import compile_bench, cpp_string, run_bench
from test_arrays import strict
from test_core import cli, make_project, node, program_output, run_project, wire
from test_fichiers import BLOCKS, CORE, program

BENCH_HEAD = r"""
#include <cstdio>
#include <string>
#include <vector>
#include "fl_json.h"

[[maybe_unused]] static std::string show(const std::string& s)
{
    std::string out;
    char buf[4];
    for (const char c : s) {
        std::snprintf(buf, sizeof buf, "%02x", static_cast<unsigned>(static_cast<unsigned char>(c)));
        out += buf;
    }
    return out;
}
[[maybe_unused]] static std::string show(double x)
{
    char buf[40];
    std::snprintf(buf, sizeof buf, "%.17g", x);
    return buf;
}
[[maybe_unused]] static std::string show(int32_t x) { return std::to_string(x); }
[[maybe_unused]] static std::string show(bool x) { return x ? "vrai" : "faux"; }
template <typename T>
[[maybe_unused]] static std::string show(const std::vector<T>& a)
{
    std::string s = "[";
    for (std::size_t k = 0; k < a.size(); ++k) {
        const T x = a[k];
        if (k) s += ",";
        s += show(x);
    }
    return s + "]";
}
template <typename T>
[[maybe_unused]] static void put(const T& x) { std::printf("%s\n", show(x).c_str()); }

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
#define TRY(...) do { try { __VA_ARGS__; } catch (const flrt::Error& e) { std::printf("%d %s\n", static_cast<int>(e.code), show(e.message).c_str()); } } while (0)

int main()
{
    const char* const ici = "banc";
    (void)ici;
"""


def run_cases(tmp_path, cases, name="banc"):
    """cases : [(instructions C++, lignes attendues)]."""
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


# --- le modèle ------------------------------------------------------------------------------------

class Fault(Exception):
    def __init__(self, at, what):
        super().__init__(what)
        self.at, self.what = at, what


class Bad(Exception):
    """Une erreur −4 levée par le runtime, avec son message."""


class Node:
    def __init__(self, kind, begin):
        self.kind, self.begin, self.end = kind, begin, begin
        self.val, self.items, self.members = None, [], []     # members : [(nom, début, fin du nom, valeur)]


def read_string(s, i):
    """Une chaîne JSON en s[i] (le guillemet) : (sa valeur, l'indice après le guillemet fermant)."""
    def hex4(i):
        u = 0
        for _ in range(4):
            c = s[i] if i < len(s) else "\0"
            d = int(c, 16) if c in "0123456789abcdefABCDEF" else -1
            if d < 0:
                raise Fault(i, "quatre chiffres hexadécimaux sont attendus après \\u")
            u = u * 16 + d
            i += 1
        return u, i
    i += 1
    out = []
    while True:
        if i >= len(s):
            raise Fault(i, "la chaîne n'a pas son guillemet fermant")
        c = s[i]
        if c == '"':
            return "".join(out), i + 1
        if ord(c) < 0x20:
            raise Fault(i, "un caractère de contrôle s'écrit échappé dans une chaîne (\\n, \\t, \\u0001…)")
        if c != "\\":
            out.append(c)
            i += 1
            continue
        i += 1
        if i >= len(s):
            raise Fault(i, "la chaîne n'a pas son guillemet fermant")
        e = s[i]
        i += 1
        if e in '"\\/':
            out.append(e)
        elif e in "bfnrt":
            out.append({"b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}[e])
        elif e == "u":
            cp, i = hex4(i)
            if 0xD800 <= cp <= 0xDBFF and s[i:i + 2] == "\\u":
                keep = i
                low, i = hex4(i + 2)
                if 0xDC00 <= low <= 0xDFFF:
                    cp = 0x10000 + ((cp - 0xD800) << 10) + (low - 0xDC00)
                else:
                    i = keep
            out.append("�" if 0xD800 <= cp <= 0xDFFF else chr(cp))
        else:
            raise Fault(i - 1, "échappement inconnu dans une chaîne : \\\", \\\\, \\/, \\b, \\f, \\n, \\r, \\t ou \\uXXXX")


def parse(s):
    def skip(i):
        while i < len(s) and s[i] in " \t\n\r":
            i += 1
        return i

    def digit(i):
        return i < len(s) and s[i] in "0123456789"

    def value(i, depth):
        if depth > 512:
            raise Fault(i, "plus de 512 niveaux imbriqués")
        c = s[i] if i < len(s) else "\0"
        if c == "{":
            v = Node("object", i)
            i = skip(i + 1)
            if s[i:i + 1] == "}":
                v.end = i + 1
                return v, i + 1
            while True:
                if s[i:i + 1] != '"':
                    raise Fault(i, "le nom d'un membre est attendu, entre guillemets")
                start = i
                name, i = read_string(s, i)
                name_end = i
                i = skip(i)
                if s[i:i + 1] != ":":
                    raise Fault(i, "« : » est attendu après le nom d'un membre")
                i = skip(i + 1)
                m, i = value(i, depth + 1)
                v.members.append((name, start, name_end, m))
                i = skip(i)
                if s[i:i + 1] == ",":
                    i = skip(i + 1)
                    continue
                if s[i:i + 1] == "}":
                    v.end = i + 1
                    return v, i + 1
                raise Fault(i, "« , » ou « } » est attendu après un membre")
        if c == "[":
            v = Node("array", i)
            i = skip(i + 1)
            if s[i:i + 1] == "]":
                v.end = i + 1
                return v, i + 1
            while True:
                item, i = value(i, depth + 1)
                v.items.append(item)
                i = skip(i)
                if s[i:i + 1] == ",":
                    i = skip(i + 1)
                    continue
                if s[i:i + 1] == "]":
                    v.end = i + 1
                    return v, i + 1
                raise Fault(i, "« , » ou « ] » est attendu après un élément")
        if c == '"':
            v = Node("string", i)
            v.val, i = read_string(s, i)
            v.end = i
            return v, i
        if c == "-" or c in "0123456789":
            v, start = Node("number", i), i
            if s[i:i + 1] == "-":
                i += 1
            if s[i:i + 1] == "0":
                i += 1
            elif digit(i):
                while digit(i):
                    i += 1
            else:
                raise Fault(i, "un chiffre est attendu")
            if s[i:i + 1] == ".":
                i += 1
                if not digit(i):
                    raise Fault(i, "un chiffre est attendu après le point")
                while digit(i):
                    i += 1
            if s[i:i + 1] in ("e", "E"):
                i += 1
                if s[i:i + 1] in ("+", "-"):
                    i += 1
                if not digit(i):
                    raise Fault(i, "un chiffre est attendu dans l'exposant")
                while digit(i):
                    i += 1
            v.val, v.end = float(s[start:i]), i
            return v, i
        for word, kind, val in (("true", "bool", True), ("false", "bool", False), ("null", "null", None)):
            if s.startswith(word, i):
                v = Node(kind, i)
                v.val, v.end = val, i + len(word)
                return v, v.end
        raise Fault(i, "une valeur est attendue : un objet, un tableau, une chaîne, un nombre, true, false ou null")

    i = skip(0)
    if i >= len(s):
        raise Fault(i, "le texte est vide")
    root, i = value(i, 0)
    i = skip(i)
    if i < len(s):
        raise Fault(i, "du texte suit la valeur")
    return root


def place(s, at):
    line, column = 1, 1
    for c in s[:at]:
        if c == "\n":
            line, column = line + 1, 1
        else:
            column += 1
    return f"ligne {line}, colonne {column}"


def subject(file):
    return f"le fichier « {file} »" if file else "le texte JSON"


def of(file):
    return f"du fichier « {file} »" if file else "du texte JSON"


def blank(text):
    return all(c in " \t\n\r" for c in text)


def parse_doc(text, file):
    try:
        return parse(text)
    except Fault as f:
        raise Bad(f"{subject(file)} n'est pas du JSON valide ({place(text, f.at)}) : {f.what}")


def index(name):
    if not name or len(name) > 9 or (len(name) > 1 and name[0] == "0") or not all(c in "0123456789" for c in name):
        return None
    return int(name)


def steps_of(at):
    """[(nom, entre crochets)]."""
    def bad(why):
        return Bad(f"emplacement JSON incorrect : « {at} » ({why})")
    steps = []
    if not at:
        return steps
    if at[0] == "/":
        i = 1
        while True:
            name = []
            while i < len(at) and at[i] != "/":
                if at[i] != "~":
                    name.append(at[i])
                    i += 1
                    continue
                e = at[i + 1] if i + 1 < len(at) else "\0"
                if e not in "01":
                    raise bad("dans la forme /a/b, « ~ » s'écrit ~0, et « / » ~1")
                name.append("~" if e == "0" else "/")
                i += 2
            steps.append(("".join(name), False))
            if i >= len(at):
                return steps
            i += 1
    i = 0
    while i < len(at):
        if at[i] == "[":
            i += 1
            if i < len(at) and at[i] == '"':
                try:
                    name, i = read_string(at, i)
                except Fault:
                    raise bad("le nom entre crochets doit être une chaîne JSON, entre guillemets")
                bracket = False
            else:
                start = i
                while i < len(at) and at[i] in "0123456789":
                    i += 1
                name = at[start:i]
                if index(name) is None:
                    raise bad("entre crochets, un indice (0, 1, 2…) ou un nom entre guillemets")
                bracket = True
            if i >= len(at) or at[i] != "]":
                raise bad("un crochet n'est pas fermé")
            i += 1
        else:
            if steps:
                if at[i] != ".":
                    raise bad(f"un point ou un crochet est attendu après « {at[:i]} »")
                i += 1
            start = i
            while i < len(at) and at[i] not in ".[]":
                i += 1
            name, bracket = at[start:i], False
            if not name:
                raise bad("un nom manque")
            if i < len(at) and at[i] == "]":
                raise bad("un crochet fermant sans crochet ouvrant")
        steps.append((name, bracket))
    return steps


def member_index(v, name):
    found = -1
    for k, m in enumerate(v.members):
        if m[0] == name:
            found = k
    return found


def child(v, step):
    if v.kind == "object":
        k = member_index(v, step[0])
        return None if k < 0 else v.members[k][3]
    n = index(step[0])
    if v.kind == "array" and n is not None and n < len(v.items):
        return v.items[n]
    return None


def find(root, steps, count):
    v = root
    for step in steps[:count]:
        if v is None:
            return None
        v = child(v, step)
    return v


def where(at):
    return f"l'emplacement « {at} »" if at else "le document"


def excerpt(text, v):
    out = ""
    for count, c in enumerate(text[v.begin:v.end], 1):
        if count > 40:
            return f"« {out}… »"
        if c in "\n\r\t":
            if not out or out[-1] != " ":
                out += " "
        else:
            out += c
    return f"« {out} »"


NOUN = {"f64": "de nombres", "i32": "d'entiers", "bool": "de booléens", "string": "de textes"}
EXPECTED = {"f64": "un nombre", "i32": "un entier", "bool": "un booléen", "string": "un texte"}


def noun(kind):
    return NOUN[kind] if isinstance(kind, str) else "de tableaux " + noun(kind[1])


def expected(kind):
    return EXPECTED[kind] if isinstance(kind, str) else "un tableau " + noun(kind[1])


NOPE = object()


def as_value(v, text, kind):
    if kind == "f64":
        return v.val if v.kind == "number" else NOPE
    if kind == "i32":
        if v.kind != "number" or not math.isfinite(v.val) or math.floor(v.val) != v.val or not -2147483648.0 <= v.val <= 2147483647.0:
            return NOPE
        return int(v.val)
    if kind == "bool":
        return v.val if v.kind == "bool" else NOPE
    if kind == "string":
        return v.val if v.kind == "string" else text[v.begin:v.end]
    if v.kind != "array":
        return NOPE
    out = [as_value(item, text, kind[1]) for item in v.items]
    return NOPE if any(x is NOPE for x in out) else out


def read(text, at, kind, fallback, file=""):
    """(valeur, trouvée) ; lève Bad."""
    steps = steps_of(at)
    if blank(text):
        return fallback, False
    root = parse_doc(text, file)
    v = find(root, steps, len(steps))
    if v is None or v.kind == "null":
        return fallback, False
    x = as_value(v, text, kind)
    if x is NOPE:
        raise Bad(f"{where(at)} {of(file)} vaut {excerpt(text, v)}, qui n'est pas {expected(kind)}")
    return x, True


def keys(text, at, file=""):
    steps = steps_of(at)
    if blank(text):
        return []
    v = find(parse_doc(text, file), steps, len(steps))
    if v is None or v.kind != "object":
        return []
    names = []
    for m in v.members:
        if m[0] not in names:
            names.append(m[0])
    return names


NATURE = {"null": "null", "bool": "booléen", "number": "nombre", "string": "chaîne", "array": "tableau", "object": "objet"}


def examine(text, at, file=""):
    steps = steps_of(at)
    if blank(text):
        return "", 0
    v = find(parse_doc(text, file), steps, len(steps))
    if v is None:
        return "", 0
    size = len(v.items) if v.kind == "array" else len(dict.fromkeys(m[0] for m in v.members)) if v.kind == "object" else 0
    return NATURE[v.kind], size


def quoted(s):
    out = ['"']
    for c in s:
        if c in '"\\':
            out.append("\\" + c)
        elif c in "\b\f\n\r\t":
            out.append({"\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t"}[c])
        elif ord(c) < 0x20:
            out.append("\\u%04x" % ord(c))
        else:
            out.append(c)
    return "".join(out) + '"'


def text_of(kind, x):
    if kind == "string":
        return quoted(x)
    if kind == "bool":
        return "true" if x else "false"
    if kind == "i32":
        return str(x)
    if kind == "f64":
        if not math.isfinite(x):
            raise Bad("un flottant infini ou NaN ne s'écrit pas en JSON")
        for digits in (15, 16, 17):
            s = "%.*g" % (digits, x)
            if float(s) == x or digits == 17:
                return s
    return "[" + ", ".join(text_of(kind[1], e) for e in x) + "]"


class Style:
    def __init__(self):
        self.newline, self.unit, self.colon, self.flat = "\n", "  ", ": ", False


def line_indent(text, at):
    start = at
    while start > 0 and text[start - 1] != "\n":
        start -= 1
    end = start
    while end < len(text) and text[end] in " \t":
        end += 1
    return text[start:end]


def first_member(v):
    if v.kind == "object" and v.members:
        return v.members[0]
    for item in v.items:
        m = first_member(item)
        if m:
            return m
    for m in v.members:
        found = first_member(m[3])
        if found:
            return found
    return None


def style(text, root):
    st = Style()
    if "\r\n" in text:
        st.newline = "\r\n"
    lf = text.find("\n", root.begin)
    st.flat = lf < 0 or lf >= root.end
    if not st.flat:
        outer = line_indent(text, root.begin)
        k = lf + 1
        while k < len(text) and text[k] in " \t":
            k += 1
        inner = text[lf + 1:k]
        if len(inner) > len(outer) and inner.startswith(outer):
            st.unit = inner[len(outer):]
    m = first_member(root)
    if m:
        st.colon = text[m[2]:m[3].begin]
    return st


def nested(steps, k, value, flat, indent, st, at):
    if k == len(steps):
        return value
    inner = indent + st.unit
    sub = nested(steps, k + 1, value, flat, inner, st, at)
    name, bracket = steps[k]
    if bracket:
        if name != "0":
            raise Bad(f"{where(at)} ne peut pas être créé : un tableau nouveau commence par son élément [0]")
        return "[" + sub + "]" if flat else "[" + st.newline + inner + sub + st.newline + indent + "]"
    named = quoted(name) + st.colon + sub
    return "{" + named + "}" if flat else "{" + st.newline + inner + named + st.newline + indent + "}"


def start_of(c, k):
    return c.members[k][1] if c.kind == "object" else c.items[k].begin


def end_of(c, k):
    return c.members[k][3].end if c.kind == "object" else c.items[k].end


def count_of(c):
    return len(c.members) if c.kind == "object" else len(c.items)


def appended(text, c, st, make):
    n = count_of(c)
    if n == 0:
        flat = st.flat or c.kind == "array"
        indent = line_indent(text, c.begin)
        added = make(True, indent) if flat else st.newline + indent + st.unit + make(False, indent + st.unit) + st.newline + indent
        return text[:c.begin + 1] + added + text[c.end - 1:]
    frm = c.begin + 1
    if n >= 2:
        frm = end_of(c, n - 2)
        while text[frm] != ",":
            frm += 1
        frm += 1
    gap = text[frm:start_of(c, n - 1)]
    if n == 1 and gap == "" and " " in st.colon:
        gap = " "
    lf = gap.rfind("\n")
    flat = lf < 0
    indent = line_indent(text, c.begin) if flat else gap[lf + 1:]
    at = end_of(c, n - 1)
    return text[:at] + "," + gap + make(flat, indent) + text[at:]


def with_value(text, at, value, file=""):
    steps = steps_of(at)
    if blank(text):
        return nested(steps, 0, value, False, "", Style(), at)
    root = parse_doc(text, file)
    st = style(text, root)
    v = root
    for k, step in enumerate(steps):
        nxt = child(v, step)
        if nxt is not None:
            v = nxt
            continue
        prefix = where(at) + " ne peut pas être écrit : "
        if v.kind == "object":
            return appended(text, v, st, lambda flat, indent: quoted(step[0]) + st.colon + nested(steps, k + 1, value, flat, indent, st, at))
        if v.kind == "array":
            n = index(step[0])
            if n is None:
                raise Bad(prefix + f"un tableau se désigne par un indice, pas par « {step[0]} »")
            if n != len(v.items):
                size = len(v.items)
                raise Bad(prefix + f"le tableau a {size} élément{'s' if size > 1 else ''} ; on en ajoute un par l'indice {size}")
            return appended(text, v, st, lambda flat, indent: nested(steps, k + 1, value, flat, indent, st, at))
        before = "".join("[" + s[0] + "]" if s[1] else ("." if j else "") + s[0] for j, s in enumerate(steps[:k]))
        raise Bad(prefix + (f"« {before} »" if k else "le document") + " n'est ni un objet ni un tableau")
    return text[:v.begin] + value + text[v.end:]


def remove_once(text, steps, file):
    """(nouveau texte ou None, conteneur objet)."""
    root = parse_doc(text, file)
    c = find(root, steps, len(steps) - 1)
    if c is None:
        return None, False
    obj = c.kind == "object"
    if obj:
        k = member_index(c, steps[-1][0])
        if k < 0:
            return None, obj
    else:
        k = index(steps[-1][0])
        if c.kind != "array" or k is None or k >= len(c.items):
            return None, obj
    n = count_of(c)
    if n == 1:
        frm, to = c.begin + 1, c.end - 1
    elif k + 1 < n:
        frm, to = start_of(c, k), start_of(c, k + 1)
    else:
        frm, to = end_of(c, k - 1), end_of(c, k)
    return text[:frm] + text[to:], obj


def without(text, at, file=""):
    steps = steps_of(at)
    if not steps:
        raise Bad("l'emplacement est vide : on ne retire pas le document entier")
    if blank(text):
        return text, False
    out, obj = remove_once(text, steps, file)
    if out is None:
        return text, False
    while obj:
        nxt, obj = remove_once(out, steps, file)
        if nxt is None:
            break
        out = nxt
    return out, True


def formatted(text, indent):
    if not 0 <= indent <= 16:
        raise Bad(f"indentation JSON hors de 0 à 16 : {indent}")
    if blank(text):
        return ""
    root = parse_doc(text, "")
    out = []

    def emit(v, depth):
        if v.kind in ("object", "array"):
            obj = v.kind == "object"
            n = count_of(v)
            out.append("{" if obj else "[")
            for k in range(n):
                if k:
                    out.append("," if indent > 0 else ", ")
                if indent > 0:
                    out.append("\n" + " " * ((depth + 1) * indent))
                if obj:
                    name, start, name_end, m = v.members[k]
                    out.append(text[start:name_end] + ": ")
                    emit(m, depth + 1)
                else:
                    emit(v.items[k], depth + 1)
            if n and indent > 0:
                out.append("\n" + " " * (depth * indent))
            out.append("}" if obj else "]")
        else:
            out.append(text[v.begin:v.end])
    emit(root, 0)
    return "".join(out)


# --- l'oracle : le module json de Python ----------------------------------------------------------

def strict_loads(text):
    def refuse(name):
        raise ValueError(name)
    return json.loads(text, parse_constant=refuse)


def changed(before, steps, value=None, remove=False):
    """Ce que doit relire json.loads après l'écriture de value (ou le retrait) aux steps, faite sur les valeurs :
    ce qui manque est créé, un tableau si le pas suivant s'écrit [n], un objet sinon."""
    if not steps:
        return value

    def lookup(c, name):
        if isinstance(c, dict):
            return c.get(name, NOPE)
        n = index(name)
        return c[n] if isinstance(c, list) and n is not None and n < len(c) else NOPE

    c = before
    for k, (name, bracket) in enumerate(steps[:-1]):
        nxt = lookup(c, name)
        if nxt is NOPE:
            nxt = [] if steps[k + 1][1] else {}
            if isinstance(c, dict):
                c[name] = nxt
            else:
                c.append(nxt)
        c = nxt
    name = steps[-1][0]
    if remove:
        if isinstance(c, dict):
            del c[name]
        else:
            del c[index(name)]
    elif isinstance(c, dict):
        c[name] = value
    elif index(name) < len(c):
        c[index(name)] = value
    else:
        c.append(value)
    return before


# --- au hasard ------------------------------------------------------------------------------------

NAMES = ["banc", "nom", "voies", "gain", "a", "b", "x.y", "[z]", "a/b", "t~1", "", "Été", "12", "0", "dup", "clé avec espace"]
NUMBERS = ["0", "-0", "1", "-12", "2.5", "2.50", "1e3", "1E-2", "-0.000", "0.1", "123456789012", "1e400", "3.0", "2147483647", "2147483648", "-2147483649"]
STRINGS = ['""', '"texte"', '"é"', '"\\u00e9t\\u00e9"', '"a\\nb"', '"\\"cité\\""', '"\\/"', '"😀"', '"\\ud83d\\ude00"', '"tab\\t"', '"2.5"']


def random_value(rng, depth):
    r = rng.random()
    if depth >= 4 or r < 0.45:
        k = rng.random()
        if k < 0.45:
            return ("num", rng.choice(NUMBERS))
        if k < 0.75:
            return ("str", rng.choice(STRINGS))
        return ("lit", rng.choice(["true", "false", "null"]))
    if r < 0.7:
        return ("arr", [random_value(rng, depth + 1) for _ in range(rng.choice([0, 1, 2, 3, 4]))])
    members = []
    for _ in range(rng.choice([0, 1, 2, 3, 4, 5])):
        name = rng.choice(NAMES)
        members.append((name, random_value(rng, depth + 1)))
    return ("obj", members)


class Look:
    """La manière d'écrire un document tiré au hasard."""
    def __init__(self, rng):
        self.pretty = rng.random() < 0.7
        self.unit = rng.choice(["  ", "    ", "\t"])
        self.colon = rng.choice([": ", ": ", ":", " : "]) if self.pretty else rng.choice([": ", ":"])
        self.comma = rng.choice([", ", ","])
        self.newline = rng.choice(["\n", "\n", "\r\n"])
        self.inline_arrays = rng.random() < 0.6
        self.rng = rng


def emit(v, look, indent):
    kind = v[0]
    if kind == "num":
        return v[1]
    if kind == "str":
        return v[1]
    if kind == "lit":
        return v[1]
    rng = look.rng
    if kind == "arr":
        if not v[1]:
            return rng.choice(["[]", "[]", "[ ]"])
        if look.pretty and not look.inline_arrays:
            inner = indent + look.unit
            return "[" + ",".join(look.newline + inner + emit(x, look, inner) for x in v[1]) + look.newline + indent + "]"
        return "[" + look.comma.join(emit(x, look, indent) for x in v[1]) + "]"
    if not v[1]:
        return rng.choice(["{}", "{}", "{ }"])
    if look.pretty:
        inner = indent + look.unit
        return "{" + ",".join(look.newline + inner + quoted(name) + look.colon + emit(x, look, inner) for name, x in v[1]) + look.newline + indent + "}"
    return "{" + look.comma.join(quoted(name) + look.colon + emit(x, look, indent) for name, x in v[1]) + "}"


def random_document(rng):
    if rng.random() < 0.25:
        v = random_value(rng, 0)
    else:
        v = ("obj", [(rng.choice(NAMES), random_value(rng, 1)) for _ in range(rng.choice([1, 2, 3, 4]))])
    look = Look(rng)
    return rng.choice(["", "", " ", look.newline]) + emit(v, look, "") + rng.choice(["", look.newline, look.newline, "  "])


def paths_of(node):
    """Les emplacements de chaque valeur du document : [[(nom, entre crochets)]]."""
    out = [[]]
    if node.kind == "object":
        for name, _, _, m in node.members:
            out += [[(name, False)] + p for p in paths_of(m)]
    elif node.kind == "array":
        for k, item in enumerate(node.items):
            out += [[(str(k), True)] + p for p in paths_of(item)]
    return out


def spelled(steps, rng):
    """Un emplacement écrit en points et crochets, ou en JSON Pointer (toujours possible)."""
    if rng.random() < 0.3 or any(name == "" for name, _ in steps):
        return "".join("/" + name.replace("~", "~0").replace("/", "~1") for name, _ in steps)
    out = ""
    for name, bracket in steps:
        if bracket:
            out += f"[{name}]"
        elif not any(c in name for c in ".[]"):
            out += ("." if out else "") + name
        else:
            out += "[" + json.dumps(name, ensure_ascii=False) + "]"
    return out


KINDS = ["string", "f64", "i32", "bool", ("arr", "f64"), ("arr", "i32"), ("arr", "string"), ("arr", "bool"), ("arr", ("arr", "f64"))]
CPP = {"string": "std::string", "f64": "double", "i32": "int32_t", "bool": "bool"}
DEFAULTS = {"string": "déf", "f64": -0.5, "i32": -7, "bool": False}


def cpp_type(kind):
    return CPP[kind] if isinstance(kind, str) else f"std::vector<{cpp_type(kind[1])}>"


def default_of(kind):
    return DEFAULTS[kind] if isinstance(kind, str) else []


def cpp_value(kind, x):
    if kind == "string":
        return cpp_string(x)
    if kind == "bool":
        return "true" if x else "false"
    if kind == "i32":
        return f"static_cast<int32_t>({x})" if x != -(1 << 31) else "static_cast<int32_t>(-2147483647 - 1)"
    if kind == "f64":
        if math.isnan(x):
            return 'std::nan("")'
        if math.isinf(x):
            return "HUGE_VAL" if x > 0 else "-HUGE_VAL"
        return float.hex(x)
    return f"{cpp_type(kind)}{{" + ", ".join(cpp_value(kind[1], e) for e in x) + "}"


def shown(kind, x):
    if kind == "string":
        return hexa(x)
    if kind == "bool":
        return "vrai" if x else "faux"
    if kind == "i32":
        return str(x)
    if kind == "f64":
        return "%.17g" % x
    return "[" + ",".join(shown(kind[1], e) for e in x) + "]"


def random_written(rng, kind):
    if kind == "string":
        return rng.choice(["", "texte", "été", "a\nb", '"x"', "\\", "\x01", "😀", "x.y"])
    if kind == "bool":
        return rng.random() < 0.5
    if kind == "i32":
        return rng.choice([0, 1, -1, 42, 2147483647, -(1 << 31)])
    if kind == "f64":
        return rng.choice([0.0, -0.0, 0.1, 2.5, 1 / 3, 1e300, 5e-324, 100.0, float("inf"), float("nan")])
    return [random_written(rng, kind[1]) for _ in range(rng.choice([0, 1, 2, 3]))]


def test_les_fonctions_suivent_le_modele(tmp_path):
    rng = random.Random(32)
    cases, checked = [], 0
    for _ in range(40):
        text = random_document(rng)
        strict_loads(text)          # le document tiré est du JSON
        for _ in range(12):
            root = parse(text)
            steps = rng.choice(paths_of(root))
            r = rng.random()
            if r < 0.25:                                   # un nom de plus, ou un autre, qui peut manquer
                steps = (steps[:-1] if steps and rng.random() < 0.5 else steps) + [(rng.choice(NAMES), False)]
            elif r < 0.35:                                 # l'indice qui suit le dernier élément, ou un au-delà
                c = find(root, steps, len(steps))
                if c is not None and c.kind == "array":
                    steps = steps + [(str(len(c.items) + rng.choice([0, 0, 1])), True)]
            at = spelled(steps, rng)
            if rng.random() < 0.04:
                at = rng.choice(["a..b", "a[", "[x]", "a]", "/a~2", '["a', "[01]", "a[1]b", "."])
            op = rng.choice(["read", "read", "read", "write", "write", "write", "remove", "keys", "examine", "format"])
            T, A = cpp_string(text), cpp_string(at)
            if op == "read":
                kind = rng.choice(KINDS)
                call = (f"{{ bool found = false; TRY(put(flrt::json_read<{cpp_type(kind)}>({T}, {A}, {cpp_value(kind, default_of(kind))}, found, ici))); "
                        "put(found); }")
                try:
                    x, found = read(text, at, kind, default_of(kind))
                    lines = [shown(kind, x), "vrai" if found else "faux"]
                except Bad as e:
                    lines = ["-4 " + hexa(str(e)), "faux"]
            elif op == "write":
                kind = rng.choice(KINDS)
                x = random_written(rng, kind)
                call = f"TRY(put(flrt::json_written<{cpp_type(kind)}>({T}, {A}, {cpp_value(kind, x)}, ici)));"
                try:
                    written = text_of(kind, x)
                    new = with_value(text, at, written)
                    lines = [hexa(new)]
                    # L'oracle : le texte nouveau est du JSON, et se relit comme le changement fait sur les valeurs.
                    assert strict_loads(new) == changed(strict_loads(text), steps_of(at), json.loads(written)), (text, at, new)
                    checked += 1
                    text = new
                except Bad as e:
                    lines = ["-4 " + hexa(str(e))]
            elif op == "remove":
                call = f"{{ bool removed = false; TRY(put(flrt::json_removed({T}, {A}, removed, ici))); put(removed); }}"
                try:
                    new, removed = without(text, at)
                    lines = [hexa(new), "vrai" if removed else "faux"]
                    if removed:
                        assert strict_loads(new) == changed(strict_loads(text), steps_of(at), remove=True), (text, at, new)
                        checked += 1
                    text = new
                except Bad as e:
                    lines = ["-4 " + hexa(str(e)), "faux"]
            elif op == "keys":
                call = f"TRY(put(flrt::json_keys({T}, {A}, ici)));"
                try:
                    lines = [shown(("arr", "string"), keys(text, at))]
                except Bad as e:
                    lines = ["-4 " + hexa(str(e))]
            elif op == "examine":
                call = f"{{ std::string n; int32_t s = -1; TRY(flrt::json_examine({T}, {A}, n, s, ici)); put(n); put(s); }}"
                try:
                    nature, size = examine(text, at)
                    lines = [hexa(nature), str(size)]
                except Bad as e:
                    lines = ["-4 " + hexa(str(e)), "", "-1"]
            else:
                indent = rng.choice([0, 2, 4])
                call = f"TRY(put(flrt::json_formatted({T}, {indent}, ici)));"
                out = formatted(text, indent)
                assert strict_loads(out) == strict_loads(text)
                lines = [hexa(out)]
            cases.append((call, lines))
    run_cases(tmp_path, cases)
    assert checked > 60, checked


# --- cas choisis ----------------------------------------------------------------------------------

RESULTATS = (
    "{\r\n"
    "    \"banc\": {\r\n"
    "        \"nom\": \"Banc 3\",\r\n"
    "        \"voies\": [1, 2, 4],\r\n"
    "        \"gain\": 2.50\r\n"
    "    },\r\n"
    "    \"mesures\": []\r\n"
    "}\r\n"
)


def test_lire_ecrire_et_retirer_dans_un_fichier(tmp_path):
    f = tmp_path / "résultats.json"
    f.write_bytes(b"\xef\xbb\xbf" + RESULTATS.encode("utf-8"))
    P = cpp_string(str(f))
    read = lambda typ, at, d: f"{{ bool t = false; put(flrt::json_file_read<{typ}>({P}, \"{at}\", {d}, t, ici)); put(t); }}"   # noqa: E731
    cases = [
        (read("double", "banc.gain", "0.0"), ["2.5", "vrai"]),
        (read("std::vector<int32_t>", "/banc/voies", "{}"), ["[1,2,4]", "vrai"]),
        (read("int32_t", "banc.voies[2]", "0"), ["4", "vrai"]),
        (read("std::string", "banc.nom", "std::string()"), [hexa("Banc 3"), "vrai"]),
        (read("std::string", "banc.voies", "std::string()"), [hexa("[1, 2, 4]"), "vrai"]),   # le texte JSON d'un tableau
        (read("double", "banc.décalage", "-1.5"), ["-1.5", "faux"]),
        # Une valeur remplacée, un membre ajouté, un objet et un tableau créés, un élément ajouté : le reste
        # du fichier ne change pas (BOM, CR LF, retrait de quatre espaces, 2.50 écrit tel quel ailleurs).
        (f"flrt::json_file_write<int32_t>({P}, \"banc.voies[1]\", 3, ici);", []),
        (f"flrt::json_file_write<std::string>({P}, \"banc.opérateur\", \"Éloïse\", ici);", []),
        (f"flrt::json_file_write<double>({P}, \"mesures[0]\", 3.3, ici);", []),
        (f"flrt::json_file_write<std::vector<double>>({P}, \"mesures[1]\", {{3.31, 3.29}}, ici);", []),
        (f"flrt::json_file_write<bool>({P}, \"essai.réglages.simulation\", true, ici);", []),
        (f"put(flrt::read_text_file({P}, ici));", [hexa(
            "{\r\n"
            "    \"banc\": {\r\n"
            "        \"nom\": \"Banc 3\",\r\n"
            "        \"voies\": [1, 3, 4],\r\n"
            "        \"gain\": 2.50,\r\n"
            "        \"opérateur\": \"Éloïse\"\r\n"
            "    },\r\n"
            "    \"mesures\": [3.2999999999999998, [3.3100000000000001, 3.29]],\r\n"
            "    \"essai\": {\r\n"
            "        \"réglages\": {\r\n"
            "            \"simulation\": true\r\n"
            "        }\r\n"
            "    }\r\n"
            "}\r\n").replace(hexa("3.2999999999999998"), hexa("3.3")).replace(hexa("3.3100000000000001"), hexa("3.31"))]),
        (f"put(flrt::json_file_keys({P}, \"\", ici));", ["[" + ",".join(hexa(k) for k in ["banc", "mesures", "essai"]) + "]"]),
        (f"{{ std::string n; int32_t s = 0; flrt::json_file_examine({P}, \"mesures\", n, s, ici); put(n); put(s); }}", [hexa("tableau"), "2"]),
        (f"put(flrt::json_file_remove({P}, \"banc.voies\", ici));", ["vrai"]),
        (f"put(flrt::json_file_remove({P}, \"mesures[0]\", ici));", ["vrai"]),
        (f"put(flrt::json_file_remove({P}, \"essai\", ici));", ["vrai"]),
        (f"put(flrt::json_file_remove({P}, \"essai\", ici));", ["faux"]),
        (f"put(flrt::read_text_file({P}, ici));", [hexa(
            "{\r\n"
            "    \"banc\": {\r\n"
            "        \"nom\": \"Banc 3\",\r\n"
            "        \"gain\": 2.50,\r\n"
            "        \"opérateur\": \"Éloïse\"\r\n"
            "    },\r\n"
            "    \"mesures\": [[3.31, 3.29]]\r\n"
            "}\r\n")]),
        # Un fichier qui n'existe pas : l'écriture le crée, indenté de deux espaces ; la suppression n'y trouve rien.
        (f"put(flrt::json_file_remove({cpp_string(str(tmp_path / 'neuf.json'))}, \"a\", ici));", ["faux"]),
        (f"flrt::json_file_write<std::vector<int32_t>>({cpp_string(str(tmp_path / 'neuf.json'))}, \"banc.voies\", {{1, 2}}, ici);", []),
        (f"put(flrt::read_text_file({cpp_string(str(tmp_path / 'neuf.json'))}, ici));",
         [hexa('{\n  "banc": {\n    "voies": [1, 2]\n  }\n}\n')]),
        # Mettre en forme : sur une ligne, ou une valeur par ligne.
        ("put(flrt::json_formatted(\"{\\\"a\\\":[1,2.50,{}],\\\"b\\\":\\\"\\\\u00e9\\\"}\", 0, ici));",
         [hexa('{"a": [1, 2.50, {}], "b": "\\u00e9"}')]),
        ("put(flrt::json_formatted(\"{\\\"a\\\":[1,2.50,{}],\\\"b\\\":\\\"\\\\u00e9\\\"}\", 2, ici));",
         [hexa('{\n  "a": [\n    1,\n    2.50,\n    {}\n  ],\n  "b": "\\u00e9"\n}')]),
    ]
    run_cases(tmp_path, cases)
    assert f.read_bytes().startswith(b"\xef\xbb\xbf{\r\n")


def test_l_encodage_du_fichier_est_garde(tmp_path):
    ansi = tmp_path / "ansi.json"
    ansi.write_bytes('{"unité": "µV"}'.encode("cp1252"))
    utf16 = tmp_path / "utf16.json"
    utf16.write_bytes(b"\xff\xfe" + '{\r\n  "été": 1\r\n}\r\n'.encode("utf-16-le"))
    A, U = cpp_string(str(ansi)), cpp_string(str(utf16))
    cases = [
        (f"flrt::json_file_write<std::string>({A}, \"symbole\", \"€ — Ω\", ici);", []),
        (f"flrt::json_file_write<double>({U}, \"hiver\", 2.5, ici);", []),
        (f"{{ bool t = false; put(flrt::json_file_read<std::string>({A}, \"symbole\", std::string(), t, ici)); }}", [hexa("€ — ?")]),
    ]
    run_cases(tmp_path, cases)
    assert ansi.read_bytes() == '{"unité": "µV", "symbole": "€ — ?"}'.encode("cp1252")
    assert utf16.read_bytes() == b"\xff\xfe" + '{\r\n  "été": 1,\r\n  "hiver": 2.5\r\n}\r\n'.encode("utf-16-le")


def test_les_erreurs(tmp_path):
    d = tmp_path / "d"
    os.makedirs(d)
    bad = d / "faux.json"
    bad.write_text('{\n  "a": 1,\n  "b": [1, 2,]\n}\n', encoding="utf-8")
    good = d / "bon.json"
    good.write_text('{"a": {"n": "douze"}, "t": [1, 2.5]}', encoding="utf-8")
    B, G, absent = cpp_string(str(bad)), cpp_string(str(good)), d / "absent.json"
    E = lambda m: ["-4 " + hexa(m)]   # noqa: E731
    cases = [
        (f"{{ bool t; TRY(flrt::json_file_read<double>({B}, \"a\", 0.0, t, ici)); }}",
         E(f"le fichier « {bad} » n'est pas du JSON valide (ligne 3, colonne 14) : une valeur est attendue : un objet, un tableau, une chaîne, un nombre, true, false ou null")),
        (f"{{ bool t; TRY(flrt::json_file_read<int32_t>({G}, \"a.n\", 0, t, ici)); }}",
         E(f"l'emplacement « a.n » du fichier « {good} » vaut « \"douze\" », qui n'est pas un entier")),
        (f"{{ bool t; TRY(flrt::json_file_read<std::vector<int32_t>>({G}, \"t\", {{}}, t, ici)); }}",
         E(f"l'emplacement « t » du fichier « {good} » vaut « [1, 2.5] », qui n'est pas un tableau d'entiers")),
        (f"{{ bool t; TRY(flrt::json_file_read<double>({cpp_string(str(absent))}, \"a\", 0.0, t, ici)); }}",
         ["-3 " + hexa(f"impossible de lire le fichier « {absent} » : introuvable")]),
        (f"TRY(flrt::json_file_write<int32_t>({cpp_string(str(d / 'rien' / 'x.json'))}, \"a\", 1, ici));",
         ["-3 " + hexa(f"impossible d'écrire le fichier « {d / 'rien' / 'x.json'} » : introuvable")]),
        (f"TRY(flrt::json_file_write<double>({G}, \"a.n.x\", 1.0, ici));",
         E("l'emplacement « a.n.x » ne peut pas être écrit : « a.n » n'est ni un objet ni un tableau")),
        (f"TRY(flrt::json_file_write<double>({G}, \"t[5]\", 1.0, ici));",
         E("l'emplacement « t[5] » ne peut pas être écrit : le tableau a 2 éléments ; on en ajoute un par l'indice 2")),
        (f"TRY(flrt::json_file_write<double>({G}, \"t.x\", 1.0, ici));",
         E("l'emplacement « t.x » ne peut pas être écrit : un tableau se désigne par un indice, pas par « x »")),
        (f"TRY(flrt::json_file_write<double>({G}, \"neuf[1]\", 1.0, ici));",
         E("l'emplacement « neuf[1] » ne peut pas être créé : un tableau nouveau commence par son élément [0]")),
        (f"TRY(flrt::json_file_write<double>({G}, \"a\", HUGE_VAL, ici));", E("un flottant infini ou NaN ne s'écrit pas en JSON")),
        (f"TRY(flrt::json_file_remove({G}, \"\", ici));", E("l'emplacement est vide : on ne retire pas le document entier")),
        (f"TRY(flrt::json_file_keys({G}, \"a..b\", ici));", E("emplacement JSON incorrect : « a..b » (un nom manque)")),
        (f"TRY(flrt::json_file_keys({G}, \"a[x]\", ici));",
         E("emplacement JSON incorrect : « a[x] » (entre crochets, un indice (0, 1, 2…) ou un nom entre guillemets)")),
        (f"TRY(flrt::json_file_keys({G}, \"/a~2\", ici));", E("emplacement JSON incorrect : « /a~2 » (dans la forme /a/b, « ~ » s'écrit ~0, et « / » ~1)")),
        ("TRY(flrt::json_formatted(\"[1]\", 17, ici));", E("indentation JSON hors de 0 à 16 : 17")),
        # 512 niveaux au plus, dans un emplacement comme dans un texte : ce qui s'écrit doit se relire.
        (f"TRY(flrt::json_file_write<int32_t>({G}, std::string(\"a\") + [] {{ std::string s; for (int k = 0; k < 512; ++k) s += \".a\"; return s; }}(), 1, ici));",
         E("emplacement JSON incorrect : « " + ".".join(["a"] * 513) + " » (plus de 512 niveaux)")),
        (f"TRY(flrt::json_file_keys({G}, [] {{ std::string s; for (int k = 0; k < 513; ++k) s += \"/a\"; return s; }}(), ici));",
         E("emplacement JSON incorrect : « " + "/a" * 513 + " » (plus de 512 niveaux)")),
        ("{ std::string t; for (int k = 0; k < 512; ++k) t += \"{\\\"a\\\":\"; t += \"1\"; for (int k = 0; k < 512; ++k) t += \"}\"; bool f; "
         "put(flrt::json_read<int32_t>(t, std::string(\"a\") + [] { std::string s; for (int k = 1; k < 512; ++k) s += \".a\"; return s; }(), 0, f, ici)); "
         "t = \"[\" + t + \"]\"; TRY(flrt::json_read<int32_t>(t, \"\", 0, f, ici)); }",
         ["1"] + E("le texte JSON n'est pas du JSON valide (ligne 1, colonne 2562) : plus de 512 niveaux imbriqués")),
        ("{ bool t; TRY(flrt::json_read<double>(\"{\\\"a\\\": 01}\", \"a\", 0.0, t, ici)); }",
         E("le texte JSON n'est pas du JSON valide (ligne 1, colonne 8) : « , » ou « } » est attendu après un membre")),
        ("{ bool t; TRY(flrt::json_read<double>(\"\\\"a\\nb\\\"\", \"\", 0.0, t, ici)); }",
         E("le texte JSON n'est pas du JSON valide (ligne 1, colonne 3) : un caractère de contrôle s'écrit échappé dans une chaîne (\\n, \\t, \\u0001…)")),
    ]
    run_cases(tmp_path, cases)
    assert good.read_text(encoding="utf-8") == '{"a": {"n": "douze"}, "t": [1, 2.5]}'      # rien n'a été écrit


# --- les blocs ------------------------------------------------------------------------------------

def test_les_groupes_json():
    groups = {b["id"]: b["group"] for b in CORE["blocks"] if b["id"].startswith("json.")}
    assert list(groups) == ["json.read", "json.write", "json.keys", "json.examine", "json.remove", "json.text_read", "json.text_write",
                            "json.text_keys", "json.text_examine", "json.text_remove", "json.format"]
    assert list(groups.values()) == ["Fichiers JSON"] * 5 + ["Texte JSON"] * 6
    assert all(BLOCKS[i]["category"] == "Fichiers" and BLOCKS[i]["includes"] == ['"fl_json.h"'] for i in groups)
    assert [b["id"] for b in CORE["blocks"] if b.get("plain")] == ["json.read", "json.write", "json.text_read", "json.text_write"]


def test_les_blocs_dans_un_programme(tmp_path):
    work = tmp_path / "travail"
    os.makedirs(work)
    S = lambda v: ("string", str(v))    # noqa: E731
    f = work / "banc é.json"
    f.write_text('{\n  "banc": {\n    "nom": "B3",\n    "voies": [1, 2, 4],\n    "gain": 2.5\n  }\n}\n', encoding="utf-8")
    rows = [
        ("json.read", {"p": S(f), "at": S("banc.gain"), "fallback": ("f64", 1)}),
        ("json.read", {"p": S(f), "at": S("/banc/voies"), "fallback": ("i32_array", [0])}),
        ("json.read", {"p": S(f), "at": S("banc.nom"), "fallback": ("string", "?")}),
        ("json.read", {"p": S(f), "at": S("banc.absent"), "fallback": ("bool", True)}),
        ("json.write", {"p": S(f), "at": S("mesures"), "value": ("f64_array", [3.3, 3.31])}),
        ("json.keys", {"p": S(f)}),
        ("json.examine", {"p": S(f), "at": S("banc.voies")}),
        ("json.remove", {"p": S(f), "at": S("banc.nom")}),
        ("json.text_write", {"at": S("id"), "value": ("i32", 7)}),
        ("json.text_read", {"text": S('{"a": [true, false]}'), "at": S("a"), "fallback": ("bool_array", [True])}),
        ("json.text_keys", {"text": S('{"z": 1, "a": 2}')}),
        ("json.text_examine", {"text": S('{"z": 1}'), "at": S("z")}),
        ("json.text_remove", {"text": S('{"z": 1, "a": 2}'), "at": S("z")}),
        ("json.format", {"text": S('{"a":[1,2]}'), "indent": ("i32", 0)}),
    ]
    code, out, d = run_project(tmp_path, {"Main": program(rows)})
    assert code == 0, out
    assert program_output(out) == [
        "2.5", "true", "[1, 2, 4]", "true", "B3", "true", "true", "false",
        str(f),
        '["banc", "mesures"]',
        "tableau", "3",
        "true",
        "{", '  "id": 7', "}",                                     # le texte composé : trois lignes
        "[true, false]", "true",
        '["z", "a"]',
        "nombre", "0",
        '{"a": 2}', "true",
        '{"a": [1, 2]}',
    ]
    assert f.read_text(encoding="utf-8") == '{\n  "banc": {\n    "voies": [1, 2, 4],\n    "gain": 2.5\n  },\n  "mesures": [3.3, 3.31]\n}\n'
    strict(d)


def test_la_valeur_par_defaut_donne_le_type(tmp_path):
    """« valeur » prend le type de « par défaut », tableaux d'une ou deux dimensions compris ; un complexe, une
    matrice ou un tableau à trois dimensions n'y sont pas admis."""
    def reader(k, block, value_pin, source):
        return [node(f"n{k}", block, 200, 20 * k)], [wire(10 * k, ("n1", "out"), (f"n{k}", "p")), wire(10 * k + 1, ("n1", "out"), (f"n{k}", "at")),
                                                    wire(10 * k + 9, (source, "out"), (f"n{k}", value_pin))]
    constants = [node("n1", "const.string", 0, 0, value="a.json"), node("n2", "const.f64_array", 0, 40, value=[1, 2]),
                 node("n3", "const.c64", 0, 80, value=[1, 2]), node("n4", "const.i32", 0, 120, value=3),
                 node("n5", "alg.matrix", 0, 160)]
    nodes, wires = list(constants), []
    for k, block, pin, source in [(6, "json.read", "fallback", "n3"), (7, "json.write", "value", "n5")]:
        n, w = reader(k, block, pin, source)
        nodes += n
        wires += w
    d = make_project(str(tmp_path / "refus"), {"Main": (nodes, wires)})
    code, out = cli("check", d)
    assert code == 1
    assert ("Types incompatibles sur l'entrée « par défaut » de « Lire une valeur JSON » : attendu une chaîne, un flottant, un entier ou un booléen, "
            "ou un tableau d'une ou deux dimensions de l'un d'eux, reçu complexe (CDB).") in out
    assert "Types incompatibles sur l'entrée « valeur » de « Écrire une valeur JSON »" in out

    nodes, wires = list(constants), []
    for k, block, pin, source in [(6, "json.read", "fallback", "n2"), (7, "json.read", "fallback", "n4"), (8, "json.write", "value", "n2")]:
        n, w = reader(k, block, pin, source)
        nodes += n
        wires += w
    d = make_project(str(tmp_path / "admis"), {"Main": (nodes, wires)})
    code, out = cli("gen", d)
    assert code == 0, out
    with open(os.path.join(d, "build", "gen", "vi_Main.cpp"), encoding="utf-8") as fh:
        cpp = fh.read()
    assert "flrt::json_file_read<std::vector<double>>(" in cpp and "flrt::json_file_read<int32_t>(" in cpp
    assert "flrt::json_file_write<std::vector<double>>(" in cpp
    strict(d)
