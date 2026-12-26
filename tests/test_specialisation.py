"""La structure de spécialisation (0.57) : dans un VI générique, un cadre par sorte de type (entier, flottant, chaîne…) ou par
type précis (f64, u8…). Chaque appel garde le premier cadre qui accepte son type T, à défaut le cadre par défaut ; le C++ de
son instance, une spécialisation de la fonction, ne contient que ce cadre. Un cadre n'est vérifié que pour les types qui le
gardent : une faute y est dite sur l'appel et dans le VI, avec le type en cause. L'analyse dit le cadre de chaque instance.
Le format 40.

    python3 -m pytest tests/test_specialisation.py
"""
import itertools
import json
import os
import shutil

from harness import Server
from test_arrays import strict
from test_core import cli, node
from test_generique import analyse, appel, ecrit, erreurs, lien, lit, projet, variable
from test_structures import generated, struct
from test_web import lance

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EXEMPLE = os.path.join(ROOT, "examples", "DemoSpecialisation")

_ids = itertools.count(1)


def cadre(bloc, broche, attributs, **props):
    """Un cadre où la valeur du tunnel d'entrée « ti » passe par un bloc jusqu'au tunnel de sortie « to »."""
    k = next(_ids)
    return ([node(f"b{k}", bloc, 60, 30, **props)],
            [lien(100 + 2 * k, "sp", "ti", f"b{k}", broche), lien(101 + 2 * k, f"b{k}", "out", "sp", "to")], attributs)


def formate(fmt, **attributs):
    return cadre("format", "v1", attributs, format=fmt)


def en_texte(**attributs):
    return cadre("str.from_any", "x", attributs)


def majuscules(**attributs):
    return cadre("str.upper", "s", attributs)


def formater(*cadres, entree="any"):
    """« Formater » : valeur (de type entree) → texte, par une spécialisation dont les cadres sont donnés."""
    sp = struct("sp", "specialize", 150, 0, 420, 200, tunnels=[("ti", "in", 40), ("to", "out", 60)], frames=cadres)
    return ([variable("valeur", "valeur", entree, "in"), variable("texte", "texte", "string", "out")],
            [lit("r", "valeur"), sp, ecrit("w", "texte", 650, 0)],
            [lien(1, "r", "out", "sp", "ti"), lien(2, "sp", "to", "w", "in")])


def principal(*valeurs, vi="Formater"):
    """Main : chaque (bloc, propriétés) donne une constante, câblée sur un appel du VI, dont le texte s'affiche."""
    nodes, wires = [], []
    for k, (bloc, props) in enumerate(valeurs):
        nodes += [node(f"c{k}", bloc, 0, 100 * k, **props), appel(f"s{k}", vi, 150, 100 * k), node(f"p{k}", "console.print", 350, 100 * k)]
        wires += [lien(10 * k + 1, f"c{k}", "out", f"s{k}", "valeur"), lien(10 * k + 2, f"s{k}", "texte", f"p{k}", "x")]
    return ([], nodes, wires)


def corps(c, cpp):
    """Le corps de la spécialisation pour T = cpp, dans le .cpp d'un VI générique."""
    debut = c.index(f"// Avec T = {cpp}\n")
    fin = c.find("// Avec T = ", debut + 1)
    return c[debut:fin if fin >= 0 else len(c)]


# --- l'exemple livré ---------------------------------------------------------------------------------------------

def test_exemple_specialisation(tmp_path):
    """DemoSpecialisation : « Formater » écrit un entier en hexadécimal, un flottant avec trois décimales, un booléen OK
    ou KO, une chaîne entre guillemets, et le reste, ici un tableau, par son cadre par défaut. Une spécialisation de la
    fonction par type, chacune avec son seul cadre ; le C++ se compile sans avertissement avec g++ et clang++."""
    d = str(tmp_path / "DemoSpecialisation")
    shutil.copytree(EXEMPLE, d)
    code, out = cli("check", d)
    assert code == 0 and "2 VI, aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(d)
    assert lignes == ["mot d'état : 0x002A", "tension : 5.432", "conforme : OK", "voie : « U_alim »", "seuils : [4.75, 5.25]"], out
    h = generated(d, "vi_Formater.h")
    assert "template <typename T>\nvoid vi_Formater(const std::string& nom, const T& valeur, std::string& ligne);" in h
    assert h.count("template <>\nvoid vi_Formater<") == 5
    c = generated(d, "vi_Formater.cpp")
    assert "son C++ change d'un type à l'autre (sa structure de spécialisation, des conversions, des littéraux)" in c
    cadres = {"uint16_t": "entier", "double": "flottant", "bool": "booléen", "std::string": "chaîne", "std::vector<double>": "défaut"}
    for cpp, nom in cadres.items():
        b = corps(c, cpp)
        assert f"template <>\nvoid vi_Formater<{cpp}>(const std::string& nom, const {cpp}& valeur, std::string& ligne)" in b
        assert b.count("// Structure de spécialisation [sp] : cadre ") == 1 and f"// Structure de spécialisation [sp] : cadre « {nom} »" in b, b
    assert 'flrt::format("0x%04X", ' in corps(c, "uint16_t") and "0x%04X" not in corps(c, "double")
    assert 'valeur ? std::string("OK") : std::string("KO")' in corps(c, "bool")
    strict(d)


# --- le choix du cadre --------------------------------------------------------------------------------------------

def test_premier_cadre_qui_accepte_le_type(tmp_path):
    """Les cadres s'essaient dans l'ordre : un octet (u8) prend le cadre « u8 », placé avant « entier », un autre entier le
    cadre « entier », un flottant le cadre « nombre réel » qui le suit, un booléen le cadre par défaut. Un cadre peut nommer
    plusieurs types. L'analyse dit, pour chaque instance, le cadre qu'elle garde."""
    vis = {"Formater": formater(formate("octet %d", values=["u8"]), formate("entier %d", values=["int", "string"]),
                                formate("nombre %.2f", values=["number"]), en_texte(default=True)),
           "Main": principal(("const.i32", {"type": "u8", "value": 7}), ("const.i32", {"value": 3}), ("const.i32", {"type": "i64", "value": 5}),
                             ("const.f64", {"value": 2.5}), ("const.bool", {"value": True}))}
    d = projet(tmp_path, vis)
    lignes, out = lance(d)
    assert lignes == ["octet 7", "entier 3", "entier 5", "nombre 2.50", "true"], out
    c = generated(d, "vi_Formater.cpp")
    for cpp, nom in (("uint8_t", "u8"), ("int32_t", "entier, chaîne"), ("int64_t", "entier, chaîne"), ("double", "nombre réel"), ("bool", "défaut")):
        assert f"// Structure de spécialisation [sp] : cadre « {nom} »" in corps(c, cpp)
    instances = analyse(d)["vis"]["Formater"]["instances"]
    assert {i["type"]: i["frames"] for i in instances} == {"u8": {"sp": 0}, "i32": {"sp": 1}, "i64": {"sp": 1}, "f64": {"sp": 2}, "bool": {"sp": 3}}
    strict(d)


def test_dans_un_cadre_t_est_connu_plus_precisement(tmp_path):
    """Dans un cadre « entier », T est un entier : « Non bit à bit » l'accepte, sans faute, alors que le VI reçoit aussi un
    flottant, qui prend le cadre par défaut."""
    k = next(_ids)
    bits = ([node(f"b{k}", "bits.not", 60, 30), node(f"x{k}", "str.from_any", 180, 30)],
            [lien(200 + 3 * k, "sp", "ti", f"b{k}", "x"), lien(201 + 3 * k, f"b{k}", "out", f"x{k}", "x"), lien(202 + 3 * k, f"x{k}", "out", "sp", "to")],
            {"values": ["int"]})
    d = projet(tmp_path, {"Formater": formater(bits, en_texte(default=True)),
                          "Main": principal(("const.i32", {"type": "u8", "value": 5}), ("const.f64", {"value": 2.5}))})
    lignes, out = lance(d)
    assert lignes == ["250", "2.5"], out
    c = generated(d, "vi_Formater.cpp")
    assert f"const uint8_t not_b{k} = static_cast<uint8_t>(~valeur);" in corps(c, "uint8_t") and "~" not in corps(c, "double")


def test_appel_generique_dans_un_cadre(tmp_path):
    """Un cadre appelle un autre VI générique, qui a sa propre spécialisation : seuls les types qui gardent ce cadre en
    font des instances. La chaîne, qui prend le cadre par défaut, ne crée pas d'instance de « Bord » ; « Majuscules »,
    qui n'accepte qu'une chaîne, n'est vérifié que pour elle."""
    bord = formater(formate("%.2f", values=["float"]), en_texte(default=True))
    k = next(_ids)
    nombre = ([appel(f"a{k}", "Bord", 60, 30)], [lien(300, "sp", "ti", f"a{k}", "valeur"), lien(301, f"a{k}", "texte", "sp", "to")], {"values": ["number"]})
    vis = {"Bord": bord, "Formater": formater(nombre, majuscules(default=True)),
           "Main": principal(("const.i32", {"value": 31}), ("const.f64", {"value": 2.5}), ("const.string", {"value": "abc"}))}
    d = projet(tmp_path, vis)
    lignes, out = lance(d)
    assert lignes == ["31", "2.50", "ABC"], out
    a = analyse(d)["vis"]
    assert sorted(i["type"] for i in a["Bord"]["instances"]) == ["f64", "i32"]
    assert sorted(i["type"] for i in a["Formater"]["instances"]) == ["f64", "i32", "string"]
    assert "template <>\nvoid vi_Bord<std::string>" not in generated(d, "vi_Bord.cpp")


# --- les fautes ---------------------------------------------------------------------------------------------------

def fautes(tmp_path, nom, vis):
    lignes, out = erreurs(projet(tmp_path, vis, nom=nom))
    return lignes


def test_fautes(tmp_path):
    """Un type qu'aucun cadre n'accepte, sans cadre par défaut ; un type inconnu ; un cadre sans type ; deux cadres par
    défaut ; la structure dans un VI qui n'est pas générique ; un tunnel de sortie que le cadre choisi ne câble pas ; une
    faute dans le cadre choisi, dite pour chaque type. Une faute dans un cadre qu'aucun appel ne garde n'est pas dite."""
    i32 = ("const.i32", {"value": 31})
    assert fautes(tmp_path, "A", {"Formater": formater(formate("0x%X", values=["int"]), formate("%.3f", values=["float"])),
                                  "Main": principal(("const.string", {"value": "x"}))}) == [
        "erreur [Main / s0] : Le VI générique « Formater » ne s'applique pas ici, avec T = chaîne : aucun cadre de la structure de "
        "spécialisation n'accepte T = chaîne : ajoutez-lui un cadre pour ce type, ou un cadre par défaut (bloc sp du VI).",
        "erreur [Formater / sp] : Aucun cadre de la structure de spécialisation n'accepte T = chaîne : ajoutez-lui un cadre pour ce "
        "type, ou un cadre par défaut (avec T = chaîne, à l'appel de « Main », bloc s0)."]
    inconnu = fautes(tmp_path, "B", {"Formater": formater(formate("0x%X", values=["entier", "f65", "Mesure"]), en_texte(default=True)),
                                     "Main": principal(i32)})
    assert ("erreur [Formater / sp] : « f65 », dans le cadre 1 de la structure de spécialisation, n'est ni une sorte de type (entier, "
            "flottant, chaîne, tableau…) ni un type de valeur que le projet connaît (f64, string, Mesure…).") in inconnu
    # Les sortes de type s'écrivent int, float… ; un nom de type doit être celui d'un type du projet. Le cadre, qui nomme des
    # types, n'est pas dit sans type.
    assert "erreur [Formater / sp] : « entier », dans le cadre 1" in "\n".join(inconnu)
    assert "erreur [Formater / sp] : « Mesure », dans le cadre 1" in "\n".join(inconnu) and "aucun type" not in "\n".join(inconnu)
    assert ("erreur [Formater / sp] : Le cadre 1 de la structure de spécialisation n'accepte aucun type, et n'est pas le cadre par "
            "défaut : il ne servirait jamais. Choisissez ses types dans les propriétés de la structure.") in fautes(
        tmp_path, "C", {"Formater": formater(formate("0x%X"), en_texte(default=True)), "Main": principal(i32)})
    assert "erreur [Formater / sp] : La structure de spécialisation a plusieurs cadres par défaut : un seul peut l'être." in fautes(
        tmp_path, "D", {"Formater": formater(en_texte(values=["int"]), en_texte(default=True), en_texte(default=True)), "Main": principal(i32)})
    assert fautes(tmp_path, "E", {"Formater": formater(formate("0x%X", values=["int"]), en_texte(default=True), entree="i32"),
                                  "Main": principal(i32)}) == [
        "erreur [Formater / sp] : La structure de spécialisation choisit son cadre selon le type T d'un VI générique : ce VI ne "
        "l'est pas. Donnez à l'une de ses entrées le type « Valeur générique (T) » ou « Nombre générique (T) ».",
        "erreur [Main / s0] : Le sous-VI « Formater » contient des erreurs."]
    assert fautes(tmp_path, "F", {"Formater": formater(([], [], {"values": ["int"]}), en_texte(default=True)), "Main": principal(i32)}) == [
        "erreur [Main / s0] : Le VI générique « Formater » ne s'applique pas ici, avec T = entier (I32) : un tunnel de sortie de la "
        "structure de spécialisation n'est pas câblé dans le cadre « entier », celui que T = entier (I32) choisit (bloc sp du VI).",
        "erreur [Formater / sp] : Un tunnel de sortie de la structure de spécialisation n'est pas câblé dans le cadre « entier », "
        "celui que T = entier (I32) choisit (avec T = entier (I32), à l'appel de « Main », bloc s0)."]
    # « Majuscules » ne prend qu'une chaîne : dans un cadre « nombre réel », c'est une faute pour chaque type qui le garde.
    nombre = majuscules(values=["number"])
    bloc = nombre[0][0]["id"]
    assert fautes(tmp_path, "G", {"Formater": formater(nombre, en_texte(default=True)),
                                  "Main": principal(("const.f64", {"value": 2.5}), i32, ("const.string", {"value": "x"}))}) == [
        f"erreur [Main / s0] : Le VI générique « Formater » ne s'applique pas ici, avec T = flottant (DBL) : types incompatibles sur "
        f"l'entrée « chaîne » de « Majuscules » : attendu chaîne, reçu flottant (DBL) (bloc {bloc} du VI).",
        f"erreur [Main / s1] : Le VI générique « Formater » ne s'applique pas ici, avec T = entier (I32) : types incompatibles sur "
        f"l'entrée « chaîne » de « Majuscules » : attendu chaîne, reçu entier (I32) (bloc {bloc} du VI).",
        f"erreur [Formater / {bloc}] : Types incompatibles sur l'entrée « chaîne » de « Majuscules » : attendu chaîne, reçu flottant "
        f"(DBL) (avec T = flottant (DBL), à l'appel de « Main », bloc s0).",
        f"erreur [Formater / {bloc}] : Types incompatibles sur l'entrée « chaîne » de « Majuscules » : attendu chaîne, reçu entier "
        f"(I32) (avec T = entier (I32), à l'appel de « Main », bloc s1)."]
    # Le même cadre, qu'aucun appel ne garde : rien n'est dit, comme pour un modèle C++ qui n'est pas instancié.
    assert fautes(tmp_path, "H", {"Formater": formater(majuscules(values=["number"]), en_texte(default=True)),
                                  "Main": principal(("const.string", {"value": "x"}))}) == []


# --- le format ----------------------------------------------------------------------------------------------------

def test_format_40(tmp_path):
    """Enregistré par l'outil, un VI qui a une structure de spécialisation passe au format 40 ; ses cadres gardent leurs
    types et leur cadre par défaut. Un VI générique sans elle reste au format 38."""
    vis = {"Formater": formater(formate("0x%X", values=["int", "u8"]), en_texte(default=True)), "Main": principal(("const.i32", {"value": 31})),
           "Copie": ([variable("v", "valeur", "any", "in"), variable("t", "texte", "auto", "out")], [lit("r", "v"), ecrit("w", "t", 200, 0)],
                     [lien(1, "r", "out", "w", "in")])}
    d = projet(tmp_path, vis)
    with Server(workspace=str(tmp_path)) as srv:
        for vi in ("Formater", "Copie"):
            st, data = srv.get(f"/api/vi?project=P&vi={vi}")
            assert st == 200, data
            st, res = srv.post("/api/vi/save", {"project": "P", "vi": vi, "data": data})
            assert st == 200, res
    with open(os.path.join(d, "Formater.vi.json"), encoding="utf-8") as f:
        data = json.load(f)
    assert data["format"] == 40
    sp = next(n for n in data["diagram"]["nodes"] if n["type"] == "specialize")
    assert [(f.get("values"), f.get("default")) for f in sp["frames"]] == [(["int", "u8"], None), (None, True)]
    with open(os.path.join(d, "Copie.vi.json"), encoding="utf-8") as f:
        assert json.load(f)["format"] == 38
