"""Date et heure, variables d'environnement, arguments du programme (0.11).

Les dates se comparent à Python (zoneinfo, mêmes fuseaux que la bibliothèque C), à l'heure de Paris :
heure d'été comprise. Les branches Windows du runtime (ligne de commande en UTF-16, variables
d'environnement à caractères larges, fichiers par _wfopen, chemin de l'exécutable) sont compilées et
exécutées ici contre des doublures des fonctions de Windows.

    python3 -m pytest tests/test_systeme.py
"""
import datetime
import math
import os
import random
from zoneinfo import ZoneInfo

from runtime_bench import compile_bench, cpp_string, run_bench
from test_arrays import strict
from test_core import cli, make_project, node, program_output, run_project, wire
from test_variables import const, show, var, rd, wr

PARIS = ZoneInfo("Europe/Paris")
DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]

BENCH_HEAD = r"""
#include <cstdio>
#include <string>
#include "fl_runtime.h"

#define TRY(...) do { try { __VA_ARGS__; } catch (const flrt::Error& e) { std::printf("%d %s\n", static_cast<int>(e.code), e.message.c_str()); } } while (0)

[[maybe_unused]] static void put(const std::string& s) { std::printf("%s\n", s.c_str()); }
[[maybe_unused]] static void put(double x) { std::printf("%.17g\n", x); }
[[maybe_unused]] static void put(bool x) { std::printf("%s\n", x ? "vrai" : "faux"); }

int main()
{
    const char* const ici = "banc";
    (void)ici;
"""


def run_cases(tmp_path, cases, env=None):
    source = BENCH_HEAD + "".join(f"    {call};\n" for call, _ in cases) + "    return 0;\n}\n"
    code, out = run_bench(compile_bench(tmp_path, source), env=env)
    assert code == 0, out
    expected = [(call, line) for call, lines in cases if lines is not None for line in lines.split("\n")]
    assert len(out) == len(expected), out
    for (call, line), got in zip(expected, out):
        assert got == line, (call, got, line)


def local(t):
    """Instant -> (date locale à Paris, millisecondes), arrondi comme flrt::local_date."""
    ms = round(t * 1000)
    return datetime.datetime.fromtimestamp(ms // 1000, PARIS), ms % 1000


def formatted(t, fmt):
    d, ms = local(t)
    codes = {"Y": f"{d.year:04d}", "y": f"{d.year % 100:02d}", "m": f"{d.month:02d}", "d": f"{d.day:02d}",
             "H": f"{d.hour:02d}", "M": f"{d.minute:02d}", "S": f"{d.second:02d}", "L": f"{ms:03d}",
             "j": f"{d.timetuple().tm_yday:03d}", "u": str(d.isoweekday()), "A": DAYS[d.weekday()], "B": MONTHS[d.month - 1],
             "F": f"{d.year:04d}-{d.month:02d}-{d.day:02d}", "T": f"{d.hour:02d}:{d.minute:02d}:{d.second:02d}", "%": "%"}
    out, i = "", 0
    while i < len(fmt):
        if fmt[i] != "%" or i + 1 == len(fmt):
            out += fmt[i]
            i += 1
            continue
        c = fmt[i + 1]
        out += codes.get(c, "%" + c)
        i += 2
    return out


def test_dates_contre_python(tmp_path):
    rng = random.Random(6)
    env = dict(os.environ, TZ="Europe/Paris")
    formats = ["%Y-%m-%d %H:%M:%S", "%F %T.%L", "%A %d %B %Y", "%d/%m/%y %Hh%M", "jour %j, %u", "100 %% %Q %", "%"]
    cases = []
    for _ in range(300):
        t = rng.choice([rng.uniform(0, 4.1e9), rng.randint(0, 4_100_000_000) + rng.choice([0.0005, 0.9995, 0.25, 0.999])])
        fmt = rng.choice(formats)
        cases.append((f"put(flrt::date_text({t!r}, {cpp_string(fmt)}, ici))", formatted(t, fmt)))
        d, ms = local(t)
        cases.append((f"{{ int32_t y, mo, d, h, mi, wd; double s; flrt::split_date({t!r}, y, mo, d, h, mi, s, wd, ici); "
                      f"std::printf(\"%d %d %d %d %d %.3f %d\\n\", y, mo, d, h, mi, s, wd); }}",
                      f"{d.year} {d.month} {d.day} {d.hour} {d.minute} {d.second + ms / 1000:.3f} {d.isoweekday()}"))
    # Composer une date : d'une heure locale à l'instant, débordements compris (mois 13, minute 90…).
    for _ in range(300):
        y, mo, day = rng.randint(1971, 2099), rng.randint(-3, 27), rng.randint(-5, 40)
        h, mi, s = rng.randint(-2, 30), rng.randint(-10, 130), rng.choice([0, 12.5, 59.999, 75.25, -3.5])
        years, months = divmod(mo - 1, 12)
        naive = datetime.datetime(y + years, months + 1, 1) + datetime.timedelta(days=day - 1, hours=h, minutes=mi, seconds=math.floor(s))
        if PARIS.utcoffset(naive - datetime.timedelta(hours=3)) != PARIS.utcoffset(naive + datetime.timedelta(hours=3)):
            continue   # près d'un changement d'heure, l'heure locale peut ne pas exister, ou exister deux fois
        expected = naive.replace(tzinfo=PARIS).timestamp() + (s - math.floor(s))
        cases.append((f"put(flrt::make_date({y}, {mo}, {day}, {h}, {mi}, {s!r}, ici))", f"{expected:.17g}"))
    # En dehors des limites : une erreur de code -4.
    cases += [("TRY(put(flrt::date_text(1e12, \"%Y\", ici)))", "-4 date hors limites : 1000000000000"),
              ("TRY(put(flrt::date_text(std::nan(\"\"), \"%Y\", ici)))", "-4 date hors limites : nan"),
              ("TRY(put(flrt::make_date(100000000, 1, 1, 0, 0, 0, ici)))", "-4 date hors limites : 100000000-1-1"),
              ("TRY(put(flrt::make_date(2026, 1, 1, 0, 0, 1e10, ici)))", "-4 date hors limites : 2026-1-1")]
    run_cases(tmp_path, cases, env=env)


def test_horodatage(tmp_path):
    source = BENCH_HEAD + "    std::printf(\"%.6f\\n\", flrt::timestamp_now());\n    return 0;\n}\n"
    before = datetime.datetime.now().timestamp()
    code, out = run_bench(compile_bench(tmp_path, source))
    after = datetime.datetime.now().timestamp()
    assert code == 0, out
    assert before - 0.01 <= float(out[0]) <= after + 0.01


def test_variables_d_environnement(tmp_path):
    env = dict(os.environ, FL_PRESENTE="déjà là", FL_VIDE="")
    env.pop("FL_ABSENTE", None)
    cases = [
        ("{ std::string v = \"x\"; put(flrt::environment_variable(std::string(\"FL_PRESENTE\"), v)); put(v); }", "vrai\ndéjà là"),
        ("{ std::string v = \"x\"; put(flrt::environment_variable(std::string(\"FL_ABSENTE\"), v)); put(v); }", "faux\n"),
        ("{ std::string v = \"x\"; put(flrt::environment_variable(std::string(\"FL_VIDE\"), v)); put(v); }", "vrai\n"),
        ("{ std::string v; put(flrt::environment_variable(std::string(\"A=B\"), v)); }", "faux"),
        ("flrt::set_environment_variable(std::string(\"FL_NOUVELLE\"), std::string(\"été\"), ici)", None),
        ("{ std::string v; put(flrt::environment_variable(std::string(\"FL_NOUVELLE\"), v)); put(v); }", "vrai\nété"),
        ("{ std::fflush(stdout); std::string out; flrt::capture_command(std::string(\"echo \\\"[$FL_NOUVELLE]\\\"\"), out); put(out); }", "[été]"),
        ("flrt::set_environment_variable(std::string(\"FL_PRESENTE\"), std::string(), ici)", None),   # vide : supprimée
        ("{ std::string v; put(flrt::environment_variable(std::string(\"FL_PRESENTE\"), v)); }", "faux"),
        ("TRY(flrt::set_environment_variable(std::string(), std::string(\"1\"), ici))", "-4 nom de variable d'environnement incorrect : «  »"),
        ("TRY(flrt::set_environment_variable(std::string(\"A=B\"), std::string(\"1\"), ici))",
         "-4 nom de variable d'environnement incorrect : « A=B »"),
    ]
    run_cases(tmp_path, cases, env=env)


# --- dans un programme généré ---------------------------------------------------------------------

def test_arguments_du_programme(tmp_path):
    """Le programme qui lit ses arguments les reçoit tous ; ses entrées se règlent toujours par --nom=…,
    en décimal, en hexadécimal ou en binaire ; rien n'est refusé, --help compris."""
    vis = {"Main": ([
        node("n1", "sys.args", 20, 20), show("n2", 300, 20),
        rd("n3", "v1", 20, 100), show("n4", 300, 100),
    ], [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "x"))],
        [var("v1", "voies", "i32", "in", 4)])}
    args = ["--voies=0x10", "mesure", "été 😀", "--autre=1", "--help", "-x"]
    code, out, d = run_project(tmp_path, vis, args=args)
    assert code == 0, out
    assert program_output(out) == ['["--voies=0x10", "mesure", "été 😀", "--autre=1", "--help", "-x"]', "16"]
    main = open(os.path.join(d, "build", "gen", "main.cpp"), encoding="utf-8").read()
    assert "flrt::Args args(argc, argv, true);" in main
    strict(d)

    # Sans ce bloc, ce qui n'est pas une entrée du VI principal reste refusé.
    vis["Main"][0][0:2] = []
    vis["Main"][1][0:1] = []
    code, out = cli("run", make_project(str(tmp_path / "b"), vis), "--", "--voies=0b101", "mesure")
    assert code == 2, out
    assert "argument inattendu : mesure" in out
    code, out = cli("run", os.path.join(str(tmp_path / "b"), "P"), "--", "--voies=0b0101_0000")
    assert code == 0, out
    assert program_output(out) == ["80"]


def test_date_environnement_et_horodatage_dans_un_programme(tmp_path, monkeypatch):
    monkeypatch.setenv("TZ", "UTC")
    vis = {"Main": ([
        # 10 décembre 2026, 15 h 30 min 45,25 s.
        const("n1", "i32", 2026, 20, 20), const("n2", "i32", 12, 20, 40), const("n3", "i32", 10, 20, 60),
        const("n4", "i32", 15, 20, 80), const("n5", "i32", 30, 20, 100), const("n6", "f64", 45.25, 20, 120),
        node("n7", "time.make", 150, 20),
        const("n8", "string", "%A %d %B %Y à %T.%L", 150, 160), node("n9", "time.format", 300, 20), show("n10", 500, 20),
        node("n11", "time.split", 300, 200),
        *[show(f"n{20 + k}", 500, 200 + 20 * k) for k in range(7)],
        # Une variable d'environnement : définie, relue, vue d'une commande.
        const("n30", "string", "FL_ESSAI", 20, 400), const("n31", "string", "été", 20, 420),
        node("n32", "sys.setenv", 150, 400),
        node("n33", "sys.getenv", 300, 450), show("n34", 500, 450), show("n35", 500, 470),
        const("n36", "string", "echo \"$FL_ESSAI\"", 20, 520), node("n37", "sys.exec", 300, 520), show("n38", 500, 520),
        # L'horodatage du moment : postérieur à 2001 (un milliard de secondes).
        node("n40", "time.now", 150, 600), node("n42", "cmp.gt", 400, 600),
        const("n43", "f64", 1e9, 300, 640), show("n44", 500, 600),
    ], [
        wire(1, ("n1", "out"), ("n7", "year")), wire(2, ("n2", "out"), ("n7", "month")), wire(3, ("n3", "out"), ("n7", "day")),
        wire(4, ("n4", "out"), ("n7", "hour")), wire(5, ("n5", "out"), ("n7", "minute")), wire(6, ("n6", "out"), ("n7", "second")),
        wire(7, ("n7", "out"), ("n9", "t")), wire(8, ("n8", "out"), ("n9", "f")), wire(9, ("n9", "out"), ("n10", "x")),
        wire(10, ("n7", "out"), ("n11", "t")),
        *[wire(20 + k, ("n11", pin), (f"n{20 + k}", "x")) for k, pin in enumerate(["year", "month", "day", "hour", "minute", "second", "weekday"])],
        wire(30, ("n30", "out"), ("n32", "name")), wire(31, ("n31", "out"), ("n32", "value")),
        wire(32, ("n30", "out"), ("n33", "name")), wire(33, ("n33", "value"), ("n34", "x")), wire(34, ("n33", "found"), ("n35", "x")),
        wire(35, ("n36", "out"), ("n37", "cmd")), wire(36, ("n37", "out"), ("n38", "x")),
        wire(40, ("n40", "out"), ("n42", "x")), wire(43, ("n43", "out"), ("n42", "y")), wire(44, ("n42", "out"), ("n44", "x")),
    ])}
    code, out, d = run_project(tmp_path, vis)
    assert code == 0, out
    assert program_output(out) == [
        "jeudi 10 décembre 2026 à 15:30:45.250",
        "2026", "12", "10", "15", "30", "45.25", "4",
        "été", "true", "été", "true",
    ]
    strict(d)


# --- les branches Windows -------------------------------------------------------------------------

WINDOWS_BENCH = r"""
// fl_runtime.h (avec la lecture des options) et fl_files.h lus comme sous Windows, contre des doublures
// des fonctions de Windows et de sa bibliothèque C.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <exception>
#include <filesystem>
#include <initializer_list>
#include <limits>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <system_error>
#include <type_traits>
#include <utility>
#include <vector>
#include <unistd.h>

// Ce que déclarent <stdio.h> et <stdlib.h> sous Windows.
FILE* _wfopen(const wchar_t* path, const wchar_t* mode);
wchar_t* _wgetenv(const wchar_t* name);
int _wputenv(const wchar_t* assignment);

#include "macros_hostiles.h"
#define _WIN32 1
#define __declspec(x)
#define __stdcall
#define FLRT_MAIN
#include "fl_runtime.h"
#include "fl_files.h"
#undef _WIN32

static std::map<std::wstring, std::wstring> g_env;
static std::vector<std::wstring> g_opened;

// UTF-16 (ou UTF-32, ici) -> UTF-8, pour rejouer un chemin avec les fonctions de Linux.
static std::string utf8(const wchar_t* w) { return flrt::narrowed(w); }

FILE* _wfopen(const wchar_t* path, const wchar_t* mode)
{
    g_opened.push_back(path);
    return std::fopen(utf8(path).c_str(), utf8(mode).c_str());
}

wchar_t* _wgetenv(const wchar_t* name)
{
    const auto it = g_env.find(name);
    return it == g_env.end() ? nullptr : &it->second[0];
}

int _wputenv(const wchar_t* assignment)
{
    const std::wstring a = assignment;
    const std::size_t eq = a.find(L'=');
    if (eq == std::wstring::npos || eq == 0) return -1;
    if (eq + 1 == a.size()) g_env.erase(a.substr(0, eq));
    else g_env[a.substr(0, eq)] = a.substr(eq + 1);
    return 0;
}

// Le chemin de l'exécutable, plus long que le premier tampon : comme Windows, la fonction tronque et
// rend la taille du tampon quand il est trop court.
static std::wstring g_module;
extern "C" unsigned long GetModuleFileNameW(HINSTANCE__*, wchar_t* buffer, unsigned long size)
{
    const std::size_t n = (std::min)(g_module.size(), static_cast<std::size_t>(size - 1));
    std::copy(g_module.begin(), g_module.begin() + static_cast<std::ptrdiff_t>(n), buffer);
    buffer[n] = 0;
    return g_module.size() < size ? static_cast<unsigned long>(g_module.size()) : size;
}

// La ligne de commande : déjà découpée, comme CommandLineToArgvW la rendrait. « 😀 » y est une paire
// de moitiés UTF-16, que narrowed doit réunir ; une moitié isolée donne U+FFFD.
static std::vector<std::wstring> g_argv = {L"banc.exe", L"--voies=0x1F", L"été", std::wstring({0xD83D, 0xDE00}), std::wstring({0xD83D, L'x'}), L"--help"};
static int g_freed = 0;
extern "C" wchar_t* GetCommandLineW(void) { static wchar_t line[] = L"banc.exe ..."; return line; }
extern "C" wchar_t** CommandLineToArgvW(const wchar_t*, int* count)
{
    *count = static_cast<int>(g_argv.size());
    wchar_t** list = new wchar_t*[g_argv.size()];
    for (std::size_t k = 0; k < g_argv.size(); ++k) list[k] = &g_argv[k][0];
    return list;
}
extern "C" void* LocalFree(void* p)
{
    delete[] static_cast<wchar_t**>(p);
    ++g_freed;
    return nullptr;
}

static void put(const std::string& s)
{
    for (const char c : s) std::printf("%02x", static_cast<unsigned>(static_cast<unsigned char>(c)));
    std::printf("\n");
}

int main(int argc, char** argv)
{
    const char* const ici = "banc";
    flrt::Args args(argc, argv, true);
    std::printf("%d %d\n", static_cast<int>(args.get_i32("voies", 4)), g_freed);
    for (const std::string& a : flrt::program_arguments()) put(a);

    g_env[L"USERPROFILE"] = L"/home/Jérôme";
    put(flrt::home_folder(ici));
    flrt::set_environment_variable(std::string("FL_BANC"), std::string("\xc3\xa9t\xc3\xa9"), ici);
    std::string v;
    std::printf("%d ", flrt::environment_variable(std::string("FL_BANC"), v) ? 1 : 0);
    put(v);

    g_module = std::wstring(L"/fake/Banc é/") + std::wstring(300, L'x') + L"/build/bin/Banc.exe";
    put(flrt::executable_folder(ici));
    put(flrt::project_folder(ici));

    const std::string file = std::string(argv[1]) + "/r\xc3\xa9sultat.txt";
    flrt::write_text_file(file, "U;I\n", true, ici);
    flrt::append_to_file(file, "1;2", true, ici);
    put(flrt::read_text_file(file, ici));
    put(utf8(g_opened.at(0).c_str()));
    return 0;
}
"""


def test_branches_windows_contre_des_doublures(tmp_path):
    exe = compile_bench(tmp_path, WINDOWS_BENCH, "banc_windows")
    code, out = run_bench(exe, str(tmp_path))
    assert code == 0, out
    hexa = lambda s: s.encode("utf-8").hex()    # noqa: E731
    assert out[0] == "31 1"                                                  # --voies=0x1F, et la liste rendue à Windows
    assert out[1:6] == [hexa(a) for a in ["--voies=0x1F", "été", "😀", "�x", "--help"]]
    assert out[6] == hexa("/home/Jérôme")
    assert out[7] == "1 " + hexa("été")
    assert out[8] == hexa("/fake/Banc é/" + "x" * 300 + "/build/bin")
    assert out[9] == hexa("/fake/Banc é/" + "x" * 300)
    assert out[10] == hexa("U;I\n1;2\n")
    assert out[11] == hexa(str(tmp_path / "résultat.txt"))
    assert (tmp_path / "résultat.txt").read_bytes() == b"\xef\xbb\xbfU;I\n1;2\n"
