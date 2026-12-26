"""Chaque symbole std:: des sources de l'outil (src/) a-t-il son en-tête ? Un compilateur plus récent que celui d'ici a moins
d'inclusions par ricochet : ce qui passe avec g++ 13 par la grâce d'un autre en-tête peut ne plus passer avec g++ 16.

Pour chaque fichier de src/ (sauf embedded_assets.cpp), les symboles std:: employés hors commentaires et chaînes, et pour
chacun l'en-tête qui le fournit : est-il inclus, directement ou par un en-tête du projet inclus directement ? La dernière
ligne dit « manques : N » ; la vérification d'une version attend zéro.

    python3 tools/entetes.py [<racine du dépôt>]
"""
import os, re, sys
NEW = os.path.join(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')
H = {
 'string': 'string', 'to_string': 'string', 'stoi': 'string', 'stod': 'string', 'getline': 'string',
 'vector': 'vector', 'map': 'map', 'multimap': 'map', 'set': 'set', 'unordered_map': 'unordered_map', 'unordered_set': 'unordered_set',
 'function': 'functional', 'sort': 'algorithm', 'stable_sort': 'algorithm', 'find': 'algorithm', 'find_if': 'algorithm', 'min': 'algorithm',
 'max': 'algorithm', 'any_of': 'algorithm', 'all_of': 'algorithm', 'none_of': 'algorithm', 'reverse': 'algorithm', 'count': 'algorithm',
 'count_if': 'algorithm', 'remove_if': 'algorithm', 'remove': 'algorithm', 'unique': 'algorithm', 'lower_bound': 'algorithm', 'upper_bound': 'algorithm',
 'min_element': 'algorithm', 'max_element': 'algorithm', 'replace': 'algorithm', 'equal': 'algorithm', 'copy': 'algorithm', 'fill': 'algorithm',
 'pair': 'utility', 'move': 'utility', 'swap': 'utility', 'make_pair': 'utility', 'forward': 'utility',
 'ostringstream': 'sstream', 'istringstream': 'sstream', 'stringstream': 'sstream',
 'getenv': 'cstdlib', 'strtod': 'cstdlib', 'strtol': 'cstdlib', 'exit': 'cstdlib', 'system': 'cstdlib', 'abs': 'cstdlib', 'strtoll': 'cstdlib', 'atoi': 'cstdlib',
 'int32_t': 'cstdint', 'int64_t': 'cstdint', 'uint8_t': 'cstdint', 'uint16_t': 'cstdint', 'uint32_t': 'cstdint', 'uint64_t': 'cstdint',
 'size_t': 'cstddef', 'unique_ptr': 'memory', 'shared_ptr': 'memory', 'make_unique': 'memory', 'make_shared': 'memory',
 'optional': 'optional', 'nullopt': 'optional', 'thread': 'thread', 'mutex': 'mutex', 'lock_guard': 'mutex', 'unique_lock': 'mutex',
 'atomic': 'atomic', 'chrono': 'chrono', 'runtime_error': 'stdexcept', 'exception': 'exception', 'numeric_limits': 'limits',
 'tuple': 'tuple', 'tie': 'tuple', 'array': 'array', 'isfinite': 'cmath', 'floor': 'cmath', 'round': 'cmath', 'fabs': 'cmath', 'isnan': 'cmath',
 'strlen': 'cstring', 'memcpy': 'cstring', 'strcmp': 'cstring', 'memset': 'cstring', 'snprintf': 'cstdio', 'printf': 'cstdio', 'fopen': 'cstdio',
 'isalnum': 'cctype', 'isdigit': 'cctype', 'isalpha': 'cctype', 'tolower': 'cctype', 'toupper': 'cctype', 'isspace': 'cctype',
 'ifstream': 'fstream', 'ofstream': 'fstream', 'cout': 'iostream', 'cerr': 'iostream', 'endl': 'iostream', 'ostream': 'ostream',
 'setw': 'iomanip', 'setprecision': 'iomanip', 'initializer_list': 'initializer_list', 'deque': 'deque', 'queue': 'queue',
 'priority_queue': 'queue', 'accumulate': 'numeric', 'iota': 'numeric', 'from_chars': 'charconv', 'to_chars': 'charconv',
 'filesystem': 'filesystem', 'error_code': 'system_error', 'condition_variable': 'condition_variable', 'ios': 'ios', 'streamsize': 'ios',
 'hex': 'ios', 'fixed': 'ios', 'list': 'list', 'greater': 'functional', 'less': 'functional', 'ref': 'functional', 'bitset': 'bitset',
 'string_view': 'string_view', 'variant': 'variant', 'any': 'any', 'regex': 'regex', 'this_thread': 'thread', 'future': 'future',
}
def symbols(path):
    try: text = open(path, encoding='utf-8').read()
    except FileNotFoundError: return set(), set(), ''
    text_nc = re.sub(r'//[^\n]*', '', text)
    text_nc = re.sub(r'"(?:\\.|[^"\\])*"', '""', text_nc)
    return set(re.findall(r'\bstd::([a-z_0-9]+)', text_nc)), set(re.findall(r'#include\s*<([^>]+)>', text)), text
def project_includes(path):
    text = open(path, encoding='utf-8').read()
    return re.findall(r'#include\s*"([^"]+)"', text)
def reachable_std(path, seen=None):
    seen = seen or set()
    if path in seen or not os.path.exists(path): return set()
    seen.add(path)
    _, inc, _ = symbols(path)
    for h in project_includes(path):
        inc |= reachable_std(os.path.join(os.path.dirname(path), h), seen)
    return inc
missing = 0
unknown = set()
for f in sorted(os.listdir(NEW)):
    if not f.endswith(('.cpp', '.h')) or f == 'embedded_assets.cpp': continue
    scope, _, _ = symbols(os.path.join(NEW, f))
    have = reachable_std(os.path.join(NEW, f))
    for s in sorted(scope):
        h = H.get(s)
        if h is None: unknown.add(s); continue
        if h not in have:
            alt = {'size_t': {'cstdio', 'cstring', 'cstdlib', 'string', 'vector'}, 'move': {'algorithm', 'memory', 'string', 'vector', 'map'}, 'pair': {'map', 'unordered_map', 'set', 'algorithm', 'vector', 'string'},
                   'min': {'string', 'vector'}, 'max': {'string', 'vector'}, 'abs': {'cmath'}, 'swap': {'algorithm', 'string', 'vector'}, 'ostream': {'iostream', 'sstream', 'fstream'},
                   'ios': {'iostream', 'sstream', 'fstream'}, 'exception': {'stdexcept'}, 'initializer_list': {'vector', 'string', 'map', 'set'}, 'getline': {'string'}}.get(s, set())
            note = ' (toléré par la norme via ' + ', '.join(sorted(alt & have)) + ')' if s in ('size_t', 'initializer_list', 'pair') and (alt & have) else ''
            if note: continue
            missing += 1
            print(f"{f}: std::{s} demande <{h}>, non inclus")
print('symboles sans correspondance connue :', sorted(unknown))
print('manques :', missing)
