"""Nœud de code C++ (0.10) : un bloc dont on écrit le corps en C++, avec ses broches d'entrée et de
sortie ; et les erreurs du compilateur rendues au bloc d'où vient la ligne fautive.

    python3 -m pytest tests/test_code.py
"""
import json
import os
import re
import shutil

from harness import ROOT, Server
from test_core import cli, make_project, node, program_output, run_project, wire
from test_structures import generated, struct
from test_variables import const, show


def pins(*items):
    """(identifiant, nom, type) -> broches d'un nœud de code."""
    return [{"id": i, "name": n, "type": t} for i, n, t in items]


def code(nid, x, y, text, inputs=(), outputs=(), w=280, h=140, **more):
    n = node(nid, "code", x, y, text=text, inputs=pins(*inputs), outputs=pins(*outputs), **more)
    n["w"], n["h"] = w, h
    return n


def diagnostics(out, kind="erreur de compilation"):
    """[(où, message)] pour les lignes « erreur de compilation [VI / nœud, ligne N] : message »."""
    found = []
    for line in out.splitlines():
        m = re.match(rf"{kind}(?: \[(.*?)\])? : (.*)$", line)
        if m:
            found.append((m.group(1) or "", m.group(2)))
    return found


# --- génération et exécution ---------------------------------------------------------------------

def test_somme_et_produit(tmp_path):
    """Deux entrées, deux sorties : le texte les emploie par leur nom."""
    nodes = [const("n1", "f64", 3, 40, 40), const("n2", "f64", 4, 40, 100),
             code("n3", 160, 40, "s = a + b;\np = a * b;", [("p1", "a", "f64"), ("p2", "b", "f64")], [("p3", "s", "f64"), ("p4", "p", "f64")],
                  title="Somme et produit"),
             show("n4", 520, 40), show("n5", 520, 100)]
    wires = [wire(1, ("n1", "out"), ("n3", "p1")), wire(2, ("n2", "out"), ("n3", "p2")),
             wire(3, ("n3", "p3"), ("n4", "x")), wire(4, ("n3", "p4"), ("n5", "x"))]
    code_, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code_ == 0, out
    assert program_output(out) == ["7", "12"]
    cpp = generated(d)
    # Le texte est le corps d'une fonction du fichier : une broche, un paramètre.
    assert ("namespace {\n\n// Code C++ « Somme et produit » [n3] : le texte du nœud\n"
            "void code_n3(double a, double b, double& s, double& p)\n{\n    s = a + b;\n    p = a * b;\n}\n\n}  // namespace\n") in cpp
    # Dans la fonction du VI : une variable par sortie, puis l'appel.
    assert "    // Code C++ « Somme et produit » [n3]\n    double s_n3{};\n    double p_n3{};\n    code_n3(3.0, 4.0, s_n3, p_n3);\n" in cpp
    # Le VI s'enregistre au format 10, le premier à connaître ce nœud.
    assert cli("check", d)[0] == 0


def test_types_des_broches(tmp_path):
    """Chaîne et tableau entrent par référence constante, un entier reçoit un flottant converti, un
    booléen et un tableau sortent."""
    text = ("double total = 0;\n"
            "for (double v : mesures) total += v;\n"
            "moyenne = mesures.empty() ? 0 : total / mesures.size();\n"
            "bon = moyenne < seuil;\n"
            "for (int k = 0; k < n; ++k) doubles.push_back(2 * k);\n"
            "texte = nom + \" : \" + std::to_string(n);")
    nodes = [node("n1", "const.f64_array", 40, 40, value=[1, 2, 6]), const("n2", "f64", 3.7, 40, 80), const("n3", "string", "lot", 40, 120),
             const("n4", "f64", 10, 40, 160),
             code("n5", 200, 40, text,
                  [("a", "mesures", "f64[]"), ("b", "n", "i32"), ("c", "nom", "string"), ("d", "seuil", "f64")],
                  [("e", "moyenne", "f64"), ("f", "bon", "bool"), ("g", "doubles", "i32[]"), ("h", "texte", "string")], h=200),
             show("n6", 560, 40), show("n7", 560, 80), show("n8", 560, 120), show("n9", 560, 160)]
    wires = [wire(1, ("n1", "out"), ("n5", "a")), wire(2, ("n2", "out"), ("n5", "b")), wire(3, ("n3", "out"), ("n5", "c")),
             wire(4, ("n4", "out"), ("n5", "d")),
             wire(5, ("n5", "e"), ("n6", "x")), wire(6, ("n5", "f"), ("n7", "x")), wire(7, ("n5", "g"), ("n8", "x")), wire(8, ("n5", "h"), ("n9", "x"))]
    code_, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code_ == 0, out
    assert program_output(out) == ["3", "true", "[0, 2, 4, 6]", "lot : 4"]
    assert "void code_n5(const std::vector<double>& mesures, int32_t n, const std::string& nom, double seuil, double& moyenne, bool& bon, " \
           "std::vector<int32_t>& doubles, std::string& texte)\n{\n" in generated(d)


def test_return_ne_quitte_que_le_noeud(tmp_path):
    """« return » termine le texte du nœud, pas le VI : ce qui suit le nœud s'exécute."""
    text = "if (x < 0) {\n    y = 0;\n    return;\n}\ny = x;"
    nodes = [const("n1", "f64", -5, 40, 40), code("n2", 140, 40, text, [("a", "x", "f64")], [("b", "y", "f64")]), show("n3", 480, 40),
             const("n4", "string", "suite", 480, 120), show("n5", 600, 120)]
    wires = [wire(1, ("n1", "out"), ("n2", "a")), wire(2, ("n2", "b"), ("n3", "x")), wire(3, ("n4", "out"), ("n5", "x"))]
    code_, out, _ = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code_ == 0, out
    assert program_output(out) == ["0", "suite"]


def test_include_remonte_en_tete_du_fichier(tmp_path):
    """Une ligne #include du texte ne peut pas rester dans une fonction : elle remonte en tête du
    fichier, et un commentaire tient sa place pour que les lignes gardent leur numéro."""
    text = "#include <numeric>\n  #  include <algorithm>   // pour std::max_element\ns = std::accumulate(t.begin(), t.end(), 0.0);\nm = *std::max_element(t.begin(), t.end());"
    nodes = [node("n1", "const.f64_array", 40, 40, value=[1, 2.5, 4]), code("n2", 180, 40, text, [("a", "t", "f64[]")], [("b", "s", "f64"), ("c", "m", "f64")]),
             show("n3", 520, 40), show("n4", 520, 80)]
    wires = [wire(1, ("n1", "out"), ("n2", "a")), wire(2, ("n2", "b"), ("n3", "x")), wire(3, ("n2", "c"), ("n4", "x"))]
    code_, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code_ == 0, out
    assert program_output(out) == ["7.5", "4"]
    cpp = generated(d)
    head = cpp[:cpp.index("void vi_Main(")]
    assert "#include <algorithm>\n" in head and "#include <numeric>\n" in head
    assert "{\n    // #include <numeric> : en tête du fichier\n    // #include <algorithm> : en tête du fichier\n    s = std::accumulate" in cpp


def test_dans_une_boucle_avec_un_registre(tmp_path):
    """Somme des carrés de 0 à 4, le calcul d'un tour étant écrit en C++ : 0 + 1 + 4 + 9 + 16."""
    loop = struct("n2", "for", 160, 40, 420, 200, tunnels=[("t1", "shift", 60)], frames=[([
        code("n3", 60, 30, "suivant = somme + i * i;", [("a", "somme", "i32"), ("b", "i", "i32")], [("c", "suivant", "i32")], w=240, h=100),
    ], [wire(10, ("n2", "t1"), ("n3", "a")), wire(11, ("n2", "i"), ("n3", "b")), wire(12, ("n3", "c"), ("n2", "t1"))])])
    nodes = [const("n1", "i32", 5, 40, 40), const("n4", "i32", 0, 40, 100), loop, show("n5", 660, 100)]
    wires = [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n4", "out"), ("n2", "t1")), wire(3, ("n2", "t1"), ("n5", "x"))]
    code_, out, _ = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code_ == 0, out
    assert program_output(out) == ["30"]


def test_ce_que_le_texte_peut_contenir(tmp_path):
    """Un en-tête du dossier « blocs » du projet, une variable statique qui garde sa valeur d'un appel au
    suivant, une erreur levée et attrapée par une gestion d'erreur du diagramme."""
    compte = "#include \"api.h\"\nstatic int appels = 0;\n++appels;\ny = api_double(x) + appels;"
    panne = "if (x > 3) throw flrt::Error(12, \"trop grand\");\ny = x;"
    loop = struct("n2", "for", 160, 40, 420, 200, tunnels=[("t1", "out", 60)], frames=[([
        code("n3", 60, 30, compte, [("a", "x", "i32")], [("b", "y", "i32")], w=260, h=120),
    ], [wire(10, ("n2", "i"), ("n3", "a")), wire(11, ("n3", "b"), ("n2", "t1"))])])
    essai = struct("n6", "try", 160, 300, 460, 200, frames=[
        ([const("n7", "f64", 5, 20, 40), code("n8", 110, 30, panne, [("a", "x", "f64")], [("b", "y", "f64")], w=260, h=100), show("n9", 390, 40)],
         [wire(20, ("n7", "out"), ("n8", "a")), wire(21, ("n8", "b"), ("n9", "x"))]),
        ([show("n10", 200, 40)], [wire(22, ("n6", "message"), ("n10", "x"))]),
        ([], [])])
    nodes = [const("n1", "i32", 3, 40, 40), loop, show("n5", 660, 100), essai]
    wires = [wire(1, ("n1", "out"), ("n2", "n")), wire(2, ("n2", "t1"), ("n5", "x"))]
    blocs = {"api.h": "#pragma once\nint api_double(int x);\n", "api.cpp": "#include \"api.h\"\n\nint api_double(int x) { return 2 * x; }\n"}
    code_, out, d = run_project(tmp_path, {"Main": (nodes, wires)}, blocs=blocs)
    assert code_ == 0, out
    # L'erreur du second nœud, attrapée ; puis, affiché plus à droite, le troisième tour : 2 × 2, plus le troisième appel.
    assert program_output(out) == ["trop grand", "7"]
    assert '#include "api.h"\n' in generated(d)


def test_texte_vide_et_chaine_brute(tmp_path):
    """Un nœud sans texte ne fait rien : ses sorties valent zéro. Une chaîne brute de plusieurs lignes
    est recopiée telle quelle, sans les espaces de mise en page."""
    raw = 's = R"(un\n  deux)";'
    nodes = [code("n1", 40, 40, "", [], [("a", "y", "f64")]), show("n2", 380, 40),
             code("n3", 40, 220, raw, [], [("a", "s", "string")]), show("n4", 380, 220)]
    wires = [wire(1, ("n1", "a"), ("n2", "x")), wire(2, ("n3", "a"), ("n4", "x"))]
    code_, out, d = run_project(tmp_path, {"Main": (nodes, wires)})
    assert code_ == 0, out
    assert program_output(out) == ["0", "un", "  deux"]
    assert 'void code_n3(std::string& s)\n{\ns = R"(un\n  deux)";\n}\n' in generated(d)
    assert "void code_n1(double& y)\n{\n}\n" in generated(d)


def test_exemple_livre(tmp_path):
    """DemoCode : moyenne et écart type d'une série de mesures, écrits en C++ dans un nœud de code."""
    shutil.copytree(os.path.join(ROOT, "examples", "DemoCode"), tmp_path / "DemoCode")
    code_, out = cli("run", str(tmp_path / "DemoCode"))
    assert code_ == 0, out
    assert program_output(out) == ["Série régulière", "moyenne (V) = 5.006", "écart type (V) = 0.0801498596380555"]
    code_, out = cli("run", str(tmp_path / "DemoCode"), "--", "--mesures_V=4,5,6,7")
    assert program_output(out) == ["Série dispersée", "moyenne (V) = 5.5", "écart type (V) = 1.11803398874989"]
    code_, out = cli("run", str(tmp_path / "DemoCode"), "--", "--mesures_V=")
    assert program_output(out) == ["Série régulière", "moyenne (V) = 0", "écart type (V) = 0"]      # « return » : sorties à zéro
    cpp = generated(str(tmp_path / "DemoCode"))
    assert cpp.index("#include <cmath>\n") < cpp.index("void vi_Main(")


# --- analyse -----------------------------------------------------------------------------------

def test_noms_et_types_des_broches(tmp_path):
    """Le nom d'une broche est celui d'une variable C++ : sa forme est vérifiée, et il est unique."""
    nodes = [const("n1", "f64", 1, 40, 40),
             code("n2", 160, 40, "", [("a", "2x", "f64"), ("b", "été", "f64"), ("c", "for", "f64"), ("d", "max", "f64"), ("e", "ok", "f64"),
                                       ("f", "ok", "f64"), ("g", "t", "liste"), ("g", "u", "f64"), ("", "v", "f64")], [("h", "libre", "f64")])]
    wires = [wire(k, ("n1", "out"), ("n2", p)) for k, p in enumerate("abcdefg")]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    code_, out = cli("check", d)
    assert code_ == 1
    assert "« 2x » ne peut pas nommer une broche de code C++ : il faut des lettres sans accent, des chiffres ou « _ », sans chiffre en tête." in out
    assert "« été » ne peut pas nommer une broche de code C++ : il faut des lettres sans accent" in out
    assert "« for » ne peut pas nommer une broche de code C++ : c'est un mot du langage, ou un nom que des en-têtes courants redéfinissent." in out
    assert "« max » ne peut pas nommer une broche de code C++ : c'est un mot du langage" in out
    assert "Deux broches de ce nœud de code portent le nom « ok »." in out
    assert "La broche « t » de ce nœud de code n'a pas de type de donnée." in out
    assert out.count("Une broche de ce nœud de code n'a pas d'identifiant qui lui soit propre.") == 2


def test_entree_a_cabler_et_types_incompatibles(tmp_path):
    nodes = [const("n1", "string", "a", 40, 40), code("n2", 160, 40, "y = x;", [("a", "x", "f64"), ("b", "z", "f64")], [("c", "y", "f64")])]
    d = make_project(str(tmp_path), {"Main": (nodes, [wire(1, ("n1", "out"), ("n2", "a"))])})
    code_, out = cli("check", d)
    assert code_ == 1
    assert "Types incompatibles sur l'entrée « x » du nœud de code : attendu flottant (DBL), reçu chaîne." in out
    assert "L'entrée « z » de ce nœud de code n'est pas câblée." in out


def test_format_10(tmp_path):
    """Un VI qui porte un nœud de code s'enregistre au format 10, avec ses dimensions ; sans ce nœud il garde
    le sien. Un format plus récent que l'outil est refusé avec ses mots."""
    with Server() as srv:
        srv.post("/api/project/create", {"name": "F"})
        diagram = {"nodes": [code("n1", 40, 40, "y = 1;", [], [("a", "y", "f64")], w=300, h=90)], "wires": []}
        assert srv.post("/api/vi/save", {"project": "F", "vi": "Main", "data": {"format": 1, "diagram": diagram}})[0] == 200
        path = os.path.join(srv.workspace, "F", "Main.vi.json")
        text = open(path, encoding="utf-8").read()
        assert text.startswith('{\n  "format": 10,\n')
        assert '{"id": "n1", "type": "code", "x": 40, "y": 40, "w": 300, "h": 90, "props": {"text": "y = 1;", "inputs": [], ' \
               '"outputs": [{"id": "a", "name": "y", "type": "f64"}]}}' in text
        # Relu et renvoyé tel quel ; trop petit, il reprend la taille minimale.
        assert srv.get("/api/vi?project=F&vi=Main")[1]["diagram"]["nodes"][0]["w"] == 300
        diagram["nodes"][0].update(w=10, h=10)
        srv.post("/api/vi/save", {"project": "F", "vi": "Main", "data": {"format": 10, "diagram": diagram}})
        node_ = json.load(open(path, encoding="utf-8"))["diagram"]["nodes"][0]
        assert (node_["w"], node_["h"]) == (160, 80)
        assert srv.post("/api/vi/save", {"project": "F", "vi": "Main", "data": {"format": 10, "diagram": {"nodes": [], "wires": []}}})[0] == 200
        assert open(path, encoding="utf-8").read().startswith('{\n  "format": 1,\n')
    d = make_project(str(tmp_path), {"Main": ([code("n1", 40, 40, "", [], [("a", "y", "f64")])], [])})
    path = os.path.join(d, "Main.vi.json")
    data = json.load(open(path, encoding="utf-8"))
    data["format"] = 99
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    code_, out = cli("check", d)
    assert "format de VI plus récent que cette version de l'outil" in out


# --- erreurs du compilateur ------------------------------------------------------------------------

def failing(tmp_path, text, **more):
    nodes = [const("n1", "f64", 2, 40, 40), code("n2", 160, 40, text, [("a", "x", "f64")], [("b", "y", "f64")], **more), show("n3", 500, 40)]
    wires = [wire(1, ("n1", "out"), ("n2", "a")), wire(2, ("n2", "b"), ("n3", "x"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    code_, out = cli("build", d)
    return code_, out, d


def test_erreur_rendue_a_la_ligne_du_texte(tmp_path):
    """Le compilateur parle de vi_Main.cpp, ligne tant : l'outil rend l'erreur au nœud, à la ligne de son texte."""
    code_, out, _ = failing(tmp_path, "double k = 3;\n\ny = x * coef;\ny += k;")
    assert code_ == 1
    found = diagnostics(out)
    assert [where for where, _ in found] == ["Main / n2, ligne 3"], out
    assert "coef" in found[0][1]
    assert "Échec de la compilation" in out


def test_ligne_juste_apres_des_inclusions_et_une_chaine_brute(tmp_path):
    """Les inclusions remontées gardent leur ligne ; avec une chaîne brute, le texte n'est pas décalé."""
    code_, out, _ = failing(tmp_path, "#include <cmath>\n#include <string>\ny = std::sqrt(x) + inconnue;")
    assert [where for where, _ in diagnostics(out)] == ["Main / n2, ligne 3"], out
    code_, out, _ = failing(tmp_path / "brut", 'const char* t = R"(a\nb)";\ny = x + inconnue;\n(void)t;')
    assert [where for where, _ in diagnostics(out)] == ["Main / n2, ligne 3"], out


def test_plusieurs_erreurs_et_break_hors_boucle(tmp_path):
    """Chaque erreur va à sa ligne. Un « break » hors d'une boucle du texte est une erreur du nœud : il
    n'interrompt pas une boucle du diagramme."""
    code_, out, _ = failing(tmp_path, "y = premier;\ny = x;\nbreak;")
    assert code_ == 1
    assert [where for where, _ in diagnostics(out)] == ["Main / n2, ligne 1", "Main / n2, ligne 3"], out


def test_erreur_hors_du_texte_va_au_noeud(tmp_path):
    """Un point-virgule oublié à la dernière ligne : où que le compilateur situe l'erreur, elle est au nœud.
    Un tableau câblé sur une entrée simple est une erreur de l'analyse, pas du compilateur ; mais une erreur
    sur la ligne de l'appel, elle aussi, irait au nœud (voir test_sorties_d_autres_compilateurs)."""
    code_, out, _ = failing(tmp_path, "y = x")
    assert code_ == 1
    found = diagnostics(out)
    assert found and all(where.startswith("Main / n2") for where, _ in found), out


def test_texte_qui_deferait_le_code_autour(tmp_path):
    """Une accolade dépareillée sortirait le texte de sa fonction, et le compilateur accuserait les blocs
    qui suivent : l'analyse la refuse, avec sa ligne. Ce qui est dans une chaîne, un caractère ou un
    commentaire ne compte pas."""
    def fault(text):
        d = make_project(str(tmp_path / str(len(os.listdir(str(tmp_path))))), {"Main": ([code("n1", 40, 40, text, [], [("a", "y", "f64")])], [])})
        code_, out = cli("check", d)
        return code_, out

    for text, where, said in [
        ("y = 1;\n}", 2, "« } » ferme une accolade que ce code n'a pas ouverte."),
        ("if (y > 0) {\n  y = 1;", 1, "« { » ouvre une accolade que ce code ne ferme pas."),
        ("y = (1 + 2;\n", 1, "« ( » ouvre une parenthèse que ce code ne ferme pas."),
        ("double t[2];\ny = t[0)];", 2, "« ) » arrive avant la fermeture de « [ », ouvert ligne 2."),
        ("y = 1; /* à finir\n", 1, "Le commentaire ouvert par « /* » n'est pas fermé."),
        ('y = 1;\nconst char* t = R"x(abc)";', 2, "La chaîne brute ouverte par « R\" » n'est pas fermée."),
        ("y = 1; // suite \\\n", 1, "La dernière ligne se termine par « \\ » : elle s'attacherait la suite du programme."),
    ]:
        code_, out = fault(text)
        assert code_ == 1 and f"erreur [Main / n1, ligne {where}] : {said}" in out, (text, out)

    fine = ("const char* a = \"}\";      // une accolade dans une chaîne : }\n"
            "char b = '{'; char c = '\\''; /* et là : ) */\n"
            "int grand = 1'000'000 + 0xFF'FF;\n"
            "wchar_t large = L'}'; if (large) { ++grand; }\n"
            'const char* r = R"x(})x";\n'
            "y = grand + (a[0] == b ? 1 : 0) + (c ? 1 : 0) + (r[0] ? 1 : 0);")
    code_, out = fault(fine)
    assert code_ == 0, out
    # Une directive autre que #include : le texte n'est plus vérifié, le préprocesseur peut tout changer.
    code_, out = fault("#if 0\n}\n#endif\ny = 1;")
    assert code_ == 0, out


def test_erreur_dans_un_bloc_du_projet(tmp_path):
    """Le gabarit d'un bloc du projet appelle une fonction qui n'existe pas : l'erreur va au bloc posé."""
    lib = {"format": 1, "library": "perso", "blocks": [
        {"id": "perso.gain", "name": "Gain", "category": "Perso", "inputs": [{"id": "x", "name": "x", "type": "f64"}],
         "outputs": [{"id": "out", "name": "y", "type": "f64"}], "expr": "perso_gain($x)"}]}
    nodes = [const("n1", "f64", 2, 40, 40), node("n2", "perso.gain", 140, 40), show("n3", 300, 40)]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "x"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)}, blocs={"perso.blocks.json": lib})
    code_, out = cli("build", d)
    assert code_ == 1
    found = diagnostics(out)
    assert [where for where, _ in found] == ["Main / n2"], out
    assert "perso_gain" in found[0][1]


def test_erreur_dans_un_en_tete_du_projet(tmp_path):
    """L'en-tête d'un bloc du projet contient une erreur que le compilateur ne voit qu'à l'usage (un modèle) :
    il dit d'où elle vient, et l'erreur va au bloc posé ; le message garde le fichier et la ligne."""
    lib = {"format": 1, "library": "perso", "blocks": [
        {"id": "perso.gain", "name": "Gain", "category": "Perso", "inputs": [{"id": "x", "name": "x", "type": "f64"}],
         "outputs": [{"id": "out", "name": "y", "type": "f64"}], "expr": "perso::gain($x)", "includes": ["\"perso.h\""]}]}
    header = "#pragma once\nnamespace perso { template <typename T> T gain(T x) { return x * facteur_inconnu(x); } }\n"
    nodes = [const("n1", "f64", 2, 40, 40), node("n2", "perso.gain", 140, 40), show("n3", 300, 40)]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "x"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)}, blocs={"perso.blocks.json": lib, "perso.h": header})
    code_, out = cli("build", d)
    assert code_ == 1
    found = diagnostics(out)
    assert len(found) == 1 and found[0][0] == "Main / n2", out
    assert found[0][1].startswith("../blocs/perso.h:2 : ") and "facteur_inconnu" in found[0][1], out


def test_erreur_dans_un_fichier_du_projet_et_edition_de_liens(tmp_path):
    """Une erreur dans un .cpp du dossier « blocs » n'appartient à aucun bloc : elle reste au projet, avec
    son fichier et sa ligne. Une fonction déclarée mais jamais définie est une erreur de l'éditeur de liens."""
    lib = {"format": 1, "library": "perso", "blocks": [
        {"id": "perso.gain", "name": "Gain", "category": "Perso", "inputs": [{"id": "x", "name": "x", "type": "f64"}],
         "outputs": [{"id": "out", "name": "y", "type": "f64"}], "expr": "perso_gain($x)", "includes": ["\"perso.h\""]}]}
    nodes = [const("n1", "f64", 2, 40, 40), node("n2", "perso.gain", 140, 40), show("n3", 300, 40)]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n2", "out"), ("n3", "x"))]
    header = "#pragma once\ndouble perso_gain(double x);\n"
    d = make_project(str(tmp_path / "a"), {"Main": (nodes, wires)},
                     blocs={"perso.blocks.json": lib, "perso.h": header, "perso.cpp": '#include "perso.h"\n\ndouble perso_gain(double x) { return x * gain; }\n'})
    code_, out = cli("build", d)
    assert code_ == 1
    found = diagnostics(out)
    assert len(found) == 1 and found[0][0] == "" and found[0][1].startswith("../blocs/perso.cpp:3 : "), out
    d = make_project(str(tmp_path / "b"), {"Main": (nodes, wires)}, blocs={"perso.blocks.json": lib, "perso.h": header})
    code_, out = cli("build", d)
    assert code_ == 1
    found = diagnostics(out)
    assert len(found) == 1 and found[0][0] == "" and "perso_gain" in found[0][1], out


def test_sorties_d_autres_compilateurs(tmp_path):
    """« filaire diagnose » lit la sortie d'un compilateur enregistrée dans un fichier : celles de MSVC et de
    clang++, et celle de g++ en français, se lisent comme celle de g++."""
    nodes = [const("n1", "f64", 2, 40, 40), code("n2", 160, 40, "double k = 3;\ny = x * coef;", [("a", "x", "f64")], [("b", "y", "f64")]),
             node("n3", "num.sqrt", 500, 40), show("n4", 600, 40)]
    wires = [wire(1, ("n1", "out"), ("n2", "a")), wire(2, ("n2", "b"), ("n3", "x")), wire(3, ("n3", "out"), ("n4", "x"))]
    d = make_project(str(tmp_path), {"Main": (nodes, wires)})
    assert cli("gen", d)[0] == 0
    lines = generated(d).split("\n")
    text = lines.index("    y = x * coef;") + 1                        # ligne du fichier où se trouve la ligne 2 du texte
    sqrt = next(k for k, l in enumerate(lines) if l.endswith("[n3]")) + 2   # ligne du calcul de la racine carrée

    def diagnose(said):
        path = os.path.join(str(tmp_path), "sortie.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(said)
        code_, out = cli("diagnose", d, path)
        assert code_ == 0, out
        return diagnostics(out) + [("avertissement " + w, m) for w, m in diagnostics(out, "avertissement de compilation")]

    call = lines.index("    code_n2(2.0, y_n2);") + 1                  # ligne de l'appel, dans la fonction du VI
    assert diagnose(f"gen/vi_Main.cpp:{call}:5: error: no matching function for call to 'code_n2'\n") == [("Main / n2", "no matching function for call to 'code_n2'")]
    msvc = (f"vi_Main.cpp\r\n"
            f"gen\\vi_Main.cpp({text},15): error C2065: 'coef': undeclared identifier\r\n"
            f"C:\\Users\\jerry\\Bureau\\P\\build\\gen\\vi_Main.cpp({text - 1}): warning C4189: 'k': local variable is initialized but not referenced\r\n"
            f"gen\\vi_Main.cpp({sqrt}) : error C3861: 'racine': identifier not found\r\n"
            f"vi_Main.obj : error LNK2019: unresolved external symbol \"double __cdecl gain(double)\" referenced in function main\r\n"
            f"bin\\P.exe : fatal error LNK1120: 1 unresolved externals\r\n")
    assert diagnose(msvc) == [
        ("Main / n2, ligne 2", "'coef': undeclared identifier"),
        ("Main / n3", "'racine': identifier not found"),
        ("", "unresolved external symbol \"double __cdecl gain(double)\" referenced in function main"),
        ("", "1 unresolved externals"),
        ("avertissement Main / n2, ligne 1", "'k': local variable is initialized but not referenced"),
    ]
    clang = (f"gen/vi_Main.cpp:{text}:15: error: use of undeclared identifier 'coef'\n"
             f"        y = x * coef;\n"
             f"              ^\n"
             f"In file included from gen/vi_Main.cpp:6:\n"
             f"gen/fl_runtime.h:120:12: error: no matching function for call to 'racine'\n"
             f"gen/vi_Main.cpp:{sqrt}:20: note: in instantiation of function template specialization 'flrt::racine<double>' requested here\n"
             f"2 errors generated.\n")
    assert diagnose(clang) == [("Main / n2, ligne 2", "use of undeclared identifier 'coef'"),
                               ("Main / n3", "gen/fl_runtime.h:120 : no matching function for call to 'racine'")]
    gcc_fr = (f"gen/vi_Main.cpp: Dans la fonction « void {{anonyme}}::code_n2(double, double&) »:\n"
              f"gen/vi_Main.cpp:{text}:17: erreur: « coef » n'a pas été déclaré dans cette portée\n"
              f"gen/fl_runtime.h: Dans l'instanciation de « T flrt::racine(T) [avec T = double] » :\n"
              f"gen/vi_Main.cpp:{sqrt}:31:   requis depuis ici\n"
              f"gen/fl_runtime.h:120:5: erreur: « sqrtt » n'est pas un membre de « std »\n"
              f"gen/vi_Main.cpp:{text - 1}:16: attention: variable « k » inutilisée [-Wunused-variable]\n")
    assert diagnose(gcc_fr) == [
        ("Main / n2, ligne 2", "« coef » n'a pas été déclaré dans cette portée"),
        ("Main / n3", "gen/fl_runtime.h:120 : « sqrtt » n'est pas un membre de « std »"),
        ("avertissement Main / n2, ligne 1", "variable « k » inutilisée [-Wunused-variable]"),
    ]
