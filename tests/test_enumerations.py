"""Énumérations (0.39) : la seconde sorte de types nommés du projet (types.json, « kind » : « enum »). La constante
d'une énumération, ses variables, ce que les blocs génériques en font, la condition dont les cas sont ses noms,
« Vers l'énumération », ses valeurs dans un cluster ; le code C++ généré (un enum class de fl_types.h, son
texte, sa recherche) ; ce que l'analyse refuse ; l'API des types.

    python3 -m pytest tests/test_enumerations.py
"""
import json
import os

from harness import Server
from test_arrays import strict
from test_clusters import projet, types_json, verifie
from test_core import check, cli, make_project, node, wire
from test_nombres import constante, ecrite, entree
from test_structures import generated, struct
from test_variables import rd, var, wr
from test_web import Plan, lance, valeurs

ETAT = {"id": "t1", "kind": "enum", "name": "État", "description": "l'état du banc", "values": [
    {"id": "e1", "name": "Arrêt", "value": 0},
    {"id": "e2", "name": "Marche", "value": 1, "description": "le banc mesure"},
    {"id": "e3", "name": "Défaut", "value": 5}]}
VOIE = {"id": "t2", "kind": "cluster", "name": "Voie", "fields": [
    {"id": "f1", "name": "numéro", "type": "u8", "default": 3},
    {"id": "f2", "name": "état", "type": "État", "default": "e2"},
    {"id": "f3", "name": "historique", "type": "État[]", "default": ["e1", "e3"]}]}
# Le cluster avant l'énumération qu'il emploie : l'ordre du fichier n'est pas celui du code.
TYPES = [VOIE, ETAT]


def etat(p, valeur):
    """La constante de l'énumération « État » qui vaut cette valeur (son identifiant)."""
    return (p.pose(node(p.suivant(), "enum", 0, 0, type="État", value=valeur)), "out")


def condition(p, selecteur, cas, **props):
    """Une condition qui rend une chaîne par cas. cas : (texte, attributs du cadre)."""
    cid = p.suivant()
    frames = []
    for k, (texte, attributs) in enumerate(cas):
        frames.append(([node(f"{cid}c{k}", "const.string", 10, 10, value=texte)], [wire(f"{cid}w{k}", (f"{cid}c{k}", "out"), (cid, "t1"))], attributs))
    p.pose(struct(cid, "case", 0, 0, 200, 120, tunnels=[("t1", "out", 40)], frames=frames, **props))
    p.fil(selecteur, (cid, "sel"))
    return (cid, "t1")


# --- constante, variable, affichage, code généré --------------------------------------------------------------------

def test_constante_variable_et_affichage(tmp_path):
    """Une énumération se pose en constante, se range dans une variable, une globale, un champ de cluster, un
    tableau ; elle se compare, se trie par sa valeur, s'affiche par son nom, et vaut son entier là où un nombre
    est attendu."""
    sv = Plan("s")   # un sous-VI : l'état suivant
    se = entree(sv, "avant", "État", "e1")
    ecrite(sv, "apres", "État", (sv.bloc("cmp.select", t=etat(sv, "e3"), s=(sv.bloc("cmp.eq", x=se, y=etat(sv, "e2")), "out"), f=etat(sv, "e2")), "out"))

    p = Plan()
    E = entree(p, "e", "État", "e3", portee="local")
    K = etat(p, "e2")
    p.sortie("constante", K)
    p.sortie("variable", E)
    p.sortie("premiere", entree(p, "sans_valeur", "État", portee="local"))             # sans valeur initiale : la première
    p.sortie("globale", (p.pose(rd(p.suivant(), "g1", 0, 0)), "out"))
    p.sortie("egales", (p.bloc("cmp.eq", x=K, y=E), "out"))
    p.sortie("plus_petite", (p.bloc("cmp.lt", x=K, y=E), "out"))
    p.sortie("plus_un", (p.bloc("num.add", x=E, y=1), "out"))                           # sa valeur, un entier de 32 bits
    ecrite(p, "en_octet", "u8", E)                                                      # d'office vers un nombre
    p.sortie("nom", (p.bloc("str.from_any", x=E), "out"))
    p.sortie("longueur_du_nom", (p.bloc("str.length", s=(p.bloc("str.from_any", x=K), "out")), "out"))
    tableau = (p.bloc("arr.build", {"repeat": 3}, e=E, e2=K, e3=etat(p, "e1")), "out")
    p.sortie("tableau", tableau)
    p.sortie("trie", (p.bloc("arr.sort", a=tableau), "out"))
    p.sortie("cherche", (p.bloc("arr.search", a=tableau, x=K), "out"))
    p.sortie("historique", entree(p, "hist", "État[]", ["e2", "e1"], portee="local"))
    voie = p.bloc("bundle", {"type": "Voie", "items": ["f2"]}, f2=E)
    p.sortie("voie", (voie, "out"))
    p.sortie("etat_de_la_voie", (p.bloc("unbundle", {"type": "Voie", "items": ["f2", "f3"]}, o=(voie, "out")), "f2"))
    p.sortie("suivant", (p.bloc("subvi", {"vi": "Suivant"}, avant=K), "apres"))
    # Un nœud de code reçoit et rend l'énumération sous son nom C++.
    code = p.pose(node(p.suivant(), "code", 0, 0, title="Inverser", text="s = e == flt::Etat::Marche ? flt::Etat::Arret : flt::Etat::Marche;",
                       inputs=[{"id": "e", "name": "e", "type": "État"}], outputs=[{"id": "s", "name": "s", "type": "État"}]))
    p.fil(K, (code, "e"))
    p.sortie("inverse", (code, "s"))
    d = projet(tmp_path, {"Main": p.vi(), "Suivant": sv.vi()}, TYPES, globals=[{"id": "g1", "name": "repli", "type": "État", "default": "e3"}])
    code_, out = cli("check", d)
    assert code_ == 0, out
    lignes, _ = lance(d)
    assert valeurs(lignes) == {
        "constante": "Marche", "variable": "Défaut", "premiere": "Arrêt", "globale": "Défaut", "egales": "false", "plus_petite": "true", "plus_un": "6",
        "en_octet": "5", "nom": "Défaut", "longueur_du_nom": "6", "tableau": "[Défaut, Marche, Arrêt]", "trie": "[Arrêt, Marche, Défaut]",
        "cherche": "1", "historique": "[Marche, Arrêt]", "voie": "{numéro: 3, état: Défaut, historique: [Arrêt, Défaut]}",
        "etat_de_la_voie": "Défaut", "suivant": "Défaut", "inverse": "Arrêt"}
    h = generated(d, "fl_types.h")
    # L'énumération est écrite avant le cluster qui l'emploie, avec ses noms d'origine en commentaire.
    assert h.index("enum class Etat : int32_t {") < h.index("struct Voie {")
    assert ("// État : l'état du banc\nenum class Etat : int32_t {\n    Arret = 0,   // « Arrêt »\n    Marche = 1,   // « Marche » : le banc mesure\n"
            "    Defaut = 5,   // « Défaut »\n};\nstd::string to_string(Etat v);\nEtat from_value(int64_t value, Etat fallback, bool& found);\n"
            "Etat from_value(const std::string& name, Etat fallback, bool& found);\n") in h
    assert "    flt::Etat etat = flt::Etat::Marche;   // « état »\n    std::vector<flt::Etat> historique{flt::Etat::Arret, flt::Etat::Defaut};\n" in h
    c = generated(d, "fl_types.cpp")
    assert '        case Etat::Defaut: return "Défaut";\n' in c and "        case 5: return Etat::Defaut;\n" in c
    assert '    if (name == "Défaut") return Etat::Defaut;\n' in c
    cpp = generated(d)
    assert "flt::Etat e = flt::Etat::Defaut;" in cpp and "flt::Etat sans_valeur = flt::Etat::Arret;" in cpp
    assert "std::vector<flt::Etat> hist{flt::Etat::Marche, flt::Etat::Arret};" in cpp
    assert "static_cast<int32_t>(e) + 1" in cpp and "en_octet = static_cast<uint8_t>(e);" in cpp and "flrt::text_of(e)" in cpp
    assert "flt::Etat repli = flt::Etat::Defaut;" in generated(d, "fl_globals.cpp")
    assert "void vi_Suivant(flt::Etat avant, flt::Etat& apres)" in generated(d, "vi_Suivant.cpp")
    strict(d)
    # La vérification rend à l'éditeur le nom C++ de l'énumération et de ses valeurs.
    with Server(workspace=str(tmp_path)) as srv:
        types = srv.post("/api/check", {"project": "P"})[1]["types"]
        assert types["État"] == {"ident": "Etat", "kind": "enum", "values": {"e1": "Arret", "e2": "Marche", "e3": "Defaut"}}
        assert types["Voie"]["fields"] == {"f1": "numero", "f2": "etat", "f3": "historique"} and "kind" not in types["Voie"]


# --- la condition ------------------------------------------------------------------------------------------------------------

def test_condition_sur_une_enumeration(tmp_path):
    """Les cas d'une condition portent les noms de l'énumération ; le cas par défaut n'est demandé que si un nom
    n'a pas le sien. Une énumération arrive aussi sur un sélecteur entier, par sa valeur."""
    p = Plan()
    trouve = p.bloc("toenum", {"type": "État"}, x=entree(p, "code", "i32", 0))
    E = (trouve, "out")
    p.sortie("tous", condition(p, E, [("à l'arrêt", {"values": ["e1"]}), ("en marche ou en défaut", {"values": ["e2", "e3"]})],
                               selector="enum", type="État"))
    p.sortie("defaut", condition(p, E, [("en marche", {"values": ["e2"]}), ("autre", {"default": True})], selector="enum", type="État"))
    p.sortie("entier", condition(p, E, [("zéro", {"values": [0]}), ("cinq", {"values": [5]}), ("autre", {"default": True})], selector="int"))
    d = projet(tmp_path, {"Main": p.vi()}, TYPES)
    for code, attendu in ((0, ("à l'arrêt", "autre", "zéro")), (1, ("en marche ou en défaut", "en marche", "autre")),
                          (5, ("en marche ou en défaut", "autre", "cinq")), (7, ("à l'arrêt", "autre", "zéro"))):   # 7 : inconnu, donc Arrêt
        lignes, _ = lance(d, f"--code={code}")
        assert valeurs(lignes) == dict(zip(("tous", "defaut", "entier"), attendu)), code
    cpp = generated(d)
    assert ("    switch (toenum_n2_out) {\n        case flt::Etat::Arret: {\n" in cpp and
            "        case flt::Etat::Marche:\n        case flt::Etat::Defaut: {\n" in cpp), cpp
    assert "        case flt::Etat::Marche: {\n" in cpp and "        default: {\n" in cpp
    assert "switch (static_cast<int32_t>(toenum_n2_out)) {" in cpp
    strict(d)

    # Ce que l'analyse refuse.
    def refus(cas, **props):
        q = Plan()
        q.sortie("s", condition(q, etat(q, "e1"), cas, **props))
        code, out = verifie(tmp_path / f"refus{len(os.listdir(tmp_path))}", {"Main": q.vi()}, TYPES)
        assert code == 1, out
        return out

    un, deux, trois = ("a", {"values": ["e1"]}), ("b", {"values": ["e2"]}), ("c", {"values": ["e3"]})
    assert ("La condition n'a de cas ni pour « Marche », « Défaut » (énumération « État »), ni par défaut : donnez-leur un cas, ou ajoutez un cas par défaut."
            in refus([un], selector="enum", type="État"))
    assert "La valeur « Arrêt » mène à deux cas de la condition." in refus([un, ("b", {"values": ["e2", "e1"]}), trois], selector="enum", type="État")
    assert ("Le cas n° 2 de la condition porte une valeur que l'énumération « État » n'a pas, ou n'a plus (\"e9\") : retirez-la du cas."
            in refus([un, ("b", {"values": ["e9"]}), ("d", {"default": True})], selector="enum", type="État"))
    assert "Le cas n° 2 de la condition n'a aucune valeur." in refus([un, ("b", {}), ("d", {"default": True})], selector="enum", type="État")
    assert "La condition a plusieurs cas par défaut : un seul peut l'être." in refus([un, ("b", {"default": True}), ("d", {"default": True})], selector="enum", type="État")
    assert "La condition aiguille sur une énumération, sans dire laquelle : choisissez-la dans ses propriétés." in refus([un, deux, trois], selector="enum")
    assert "La condition aiguille sur une énumération que le projet n'a pas : « Mode »." in refus([un, deux, trois], selector="enum", type="Mode")
    assert "« Voie » est un cluster : une condition aiguille sur une énumération, pas sur un cluster." in refus([un, deux, trois], selector="enum", type="Voie")
    assert "Le sélecteur de la condition (« selector ») est « bool », « int », « string » ou « enum »." in refus([un], selector="octet")
    # Un sélecteur d'une autre nature que les cas : le message dit de la changer.
    q = Plan()
    q.sortie("s", condition(q, q.k("texte"), [un, deux, trois], selector="enum", type="État"))
    code, out = verifie(tmp_path / "nature", {"Main": q.vi()}, TYPES)
    assert code == 1 and "attendu énumération « État », reçu chaîne. Les cas de cette condition sont faits pour un autre type de sélecteur" in out, out


# --- vers l'énumération ----------------------------------------------------------------------------------------------------------

def test_vers_l_enumeration(tmp_path):
    """D'un entier de n'importe quel type, la valeur qui le vaut ; d'une chaîne, la valeur de ce nom. Ce qui n'est
    ni l'un ni l'autre donne la valeur « à défaut », la première si rien n'y est câblé, et « connue ? » le dit."""
    p = Plan()
    cas = {"i32_1": 1, "nom": "Défaut", "inconnu": 7, "nom_inconnu": "défaut", "vide": ""}
    for nom, x in cas.items():
        n = p.bloc("toenum", {"type": "État"}, x=x)
        p.sortie(nom, (n, "out"))
        p.sortie(nom + "_connue", (n, "found"))
    for t, v in (("u8", 5), ("i8", -1), ("i64", 5), ("u64", 18446744073709551615), ("i64", 4294967301)):   # 2^32 + 5 n'est pas 5
        n = p.bloc("toenum", {"type": "État"}, x=constante(p, t, v), fallback=etat(p, "e2"))
        p.sortie(f"{t}_{v}", (n, "out"))
        p.sortie(f"{t}_{v}_connue", (n, "found"))
    d = projet(tmp_path, {"Main": p.vi()}, TYPES)
    lignes, _ = lance(d)
    assert valeurs(lignes) == {
        "i32_1": "Marche", "i32_1_connue": "true", "nom": "Défaut", "nom_connue": "true", "inconnu": "Arrêt", "inconnu_connue": "false",
        "nom_inconnu": "Arrêt", "nom_inconnu_connue": "false", "vide": "Arrêt", "vide_connue": "false",
        "u8_5": "Défaut", "u8_5_connue": "true", "i8_-1": "Marche", "i8_-1_connue": "false", "i64_5": "Défaut", "i64_5_connue": "true",
        "u64_18446744073709551615": "Marche", "u64_18446744073709551615_connue": "false", "i64_4294967301": "Marche", "i64_4294967301_connue": "false"}
    cpp = generated(d)
    assert "flt::from_value(flrt::enum_key(1), flt::Etat::Arret, " in cpp and 'flt::from_value(flrt::enum_key(std::string("Défaut")), flt::Etat::Arret, ' in cpp
    assert "flt::from_value(flrt::enum_key(uint8_t{5}), flt::Etat::Marche, " in cpp
    strict(d)
    # Ni un flottant, ni un booléen, ni un cluster.
    for source, recu in ((2.5, "flottant (DBL)"), (True, "booléen")):
        q = Plan()
        q.sortie("s", (q.bloc("toenum", {"type": "État"}, x=source), "out"))
        code, out = verifie(tmp_path / recu[:4], {"Main": q.vi()}, TYPES)
        assert code == 1 and f"Types incompatibles sur l'entrée « valeur » de « Vers l'énumération État » : attendu un entier ou une chaîne, reçu {recu}." in out, out
    # Un nœud qui ne désigne aucune énumération, une qui n'existe pas, un cluster ; une constante d'une valeur disparue.
    for props, message in (({}, "Ce nœud ne désigne aucune énumération : choisissez-en une, ou créez-la dans la page des types."),
                           ({"type": "Mode"}, "Le projet n'a pas d'énumération « Mode » : choisissez-en une autre, ou créez-la dans la page des types."),
                           ({"type": "Voie"}, "« Voie » est un cluster : ce nœud est fait pour une énumération.")):
        for genre in ("enum", "toenum"):
            code, out = verifie(tmp_path / f"n{len(os.listdir(tmp_path))}", {"Main": ([node("n1", genre, 0, 0, **props)], [])}, TYPES)
            assert code == 1 and message in out, out
    code, out = verifie(tmp_path / "disparue", {"Main": ([node("n1", "enum", 0, 0, type="État", value="e9")], [])}, TYPES)
    assert code == 1 and "Cette constante vaut une valeur que l'énumération « État » n'a pas, ou n'a plus (« e9 ») : choisissez-en une autre dans ses propriétés." in out


# --- ce que les blocs en font ------------------------------------------------------------------------------------------------------

def test_ce_que_les_blocs_refusent(tmp_path):
    """Une énumération ne se compare pas à un nombre sans le dire, ne s'écrit pas dans un fichier JSON, ne
    s'assemble pas comme un cluster ; une énumération n'en vaut pas une autre."""
    autre = {"id": "t3", "kind": "enum", "name": "Mode", "values": [{"id": "m1", "name": "Auto", "value": 0}, {"id": "m2", "name": "Manuel", "value": 1}]}
    mode = lambda p: (p.pose(node(p.suivant(), "enum", 0, 0, type="Mode", value="m1")), "out")
    cas = [
        (lambda p: p.bloc("cmp.eq", x=etat(p, "e1"), y=0), "Types incompatibles : les entrées de ce bloc doivent être de même nature (énumération « État » et entier (I32) reçus)."),
        (lambda p: p.bloc("cmp.eq", x=etat(p, "e1"), y=mode(p)), "de même nature (énumération « État » et énumération « Mode » reçus)."),
        (lambda p: p.bloc("json.text_write", text="{}", at="e", value=etat(p, "e1")), "attendu une chaîne, un flottant, un entier ou un booléen, ou un tableau d'une ou deux dimensions de l'un d'eux, reçu énumération « État »."),
        (lambda p: p.bloc("bundle", {"type": "État", "items": []}), "« État » est une énumération : « Assembler » est fait pour un cluster."),
        (lambda p: p.bloc("unbundle", {"type": "État", "items": []}, o=etat(p, "e1")), "« État » est une énumération : « Désassembler » est fait pour un cluster."),
        (lambda p: p.bloc("num.sqrt", x="texte"), "attendu flottant (DBL), reçu chaîne"),
        (lambda p: p.bloc("str.length", s=etat(p, "e1")), "attendu chaîne, reçu énumération « État »"),
    ]
    for k, (pose, message) in enumerate(cas):
        p = Plan()
        nid = pose(p)
        if k not in (3,):
            p.affiche((nid, "out")) if k != 4 else None
        code, out = verifie(tmp_path / f"cas{k}", {"Main": p.vi()}, TYPES + [autre])
        assert code == 1 and message in out, (k, out)
    # Ce qui passe : un nombre attendu reçoit la valeur, une sélection garde l'énumération.
    p = Plan()
    p.sortie("racine", (p.bloc("num.sqrt", x=etat(p, "e3")), "out"))
    p.sortie("choix", (p.bloc("cmp.select", t=etat(p, "e1"), s=True, f=etat(p, "e3")), "out"))
    p.sortie("bits", (p.bloc("bits.or", x=etat(p, "e3"), y=2), "out"))
    d = projet(tmp_path / "passe", {"Main": p.vi()}, TYPES)
    lignes, _ = lance(d)
    assert valeurs(lignes) == {"racine": "%.15g" % 5 ** 0.5, "choix": "Arrêt", "bits": "7"}
    strict(d)


# --- types.json ------------------------------------------------------------------------------------------------------------------

def test_types_json_en_erreur(tmp_path):
    """Une énumération mal faite, écrite à la main : ses fautes sont dites, et rien ne se génère."""
    V = lambda vid, name, value=None: dict({"id": vid, "name": name}, **({} if value is None else {"value": value}))
    E = lambda values, name="État": {"id": "t1", "kind": "enum", "name": name, "values": values}
    cas = [
        ([E([])], "L'énumération « État » n'a aucune valeur : il lui en faut au moins une."),
        ([E([V("a", "Arrêt", 0), V("b", "Arrêt", 1)])], "Deux valeurs de l'énumération « État » portent le nom « Arrêt »."),
        ([E([V("a", "Arrêt", 3), V("b", "Marche", 3)])], "Les valeurs « Arrêt » et « Marche » de l'énumération « État » valent toutes deux 3 : chacune a son entier."),
        ([E([V("a", "Arrêt", 1.5)])], "La valeur « Arrêt » de l'énumération « État » ne vaut pas un entier de 32 bits."),
        ([E([V("a", "Arrêt", "zéro")])], "La valeur « Arrêt » de l'énumération « État » ne vaut pas un entier de 32 bits."),
        ([E([V("a", "", 0)])], "Une valeur de l'énumération « État » n'a pas de nom."),
        ([E([V("é", "Arrêt", 0)])], "La valeur « Arrêt » de l'énumération « État » a un identifiant qui ne convient pas (« é »)"),
        ([E([V("a", "x", 0)]), {"id": "t2", "kind": "enum", "name": "Etat", "values": [V("a", "y", 0)]}], "Les types « État » et « Etat » s'écrivent tous deux « Etat » en C++"),
        ([E([V("a", "x", 0)]), {"id": "t2", "kind": "cluster", "name": "C", "fields": [{"id": "f", "name": "e", "type": "État", "default": "z"}]}],
         "La valeur initiale du champ « e » du type « C » n'est pas une valeur de l'énumération « État » (\"z\")."),
        ([E([V("a", "x", 0)]), {"id": "t2", "kind": "cluster", "name": "C", "fields": [{"id": "f", "name": "e", "type": "État[]", "default": "a"}]}],
         "La valeur initiale du champ « e » du type « C » n'est pas un tableau."),
    ]
    for k, (types, message) in enumerate(cas):
        d = projet(tmp_path / f"cas{k}", {"Main": ([], [])}, types)
        code, out = cli("check", d)
        assert code == 1 and message in out, (k, out)
        code, out = cli("gen", d)
        assert code != 0 and "Les types du projet contiennent des erreurs : corrigez-les avant de générer le code." in out, (k, out)
    # Deux noms qui s'écriraient de même en C++ : le second reçoit un rang, sans erreur.
    d = projet(tmp_path / "rang", {"Main": ([node("n1", "enum", 0, 0, type="État", value="b"), node("n2", "console.print", 200, 0)],
                                          [wire(1, ("n1", "out"), ("n2", "x"))])}, [E([V("a", "Arrêt", 0), V("b", "Arret", 1), V("c", "class", 2)])])
    lignes, _ = lance(d)
    assert lignes == ["Arret"]
    assert "    Arret = 0,   // « Arrêt »\n    Arret_2 = 1,   // « Arret »\n    class_ = 2,   // « class »\n" in generated(d, "fl_types.h")
    strict(d)
    # Une valeur qui ne dit pas ce qu'elle vaut suit la précédente, comme en C.
    d = projet(tmp_path / "suite", {"Main": ([], [])}, [E([V("a", "A"), V("b", "B", 10), V("c", "C"), V("d", "D", -3), V("e", "E")])])
    code, out = cli("gen", d)
    assert code == 0, out
    assert "    A = 0,\n    B = 10,\n    C = 11,\n    D = -3,\n    E = -2,\n" in generated(d, "fl_types.h")
    # Une macro du projet du nom d'une valeur la remplacerait dans le code.
    d = projet(tmp_path / "macro", {"Main": ([], [])}, [E([V("a", "MAX", 0)])])
    with open(os.path.join(d, "macros.json"), "w", encoding="utf-8") as f:
        json.dump({"format": 1, "macros": [{"name": "MAX", "value": "8"}]}, f)
    code, out = cli("check", d)
    assert code == 1 and "La valeur « MAX » de l'énumération « État » s'écrit « MAX » en C++, comme une macro du projet" in out, out
    # Une valeur initiale qui n'est pas de l'énumération : d'une variable, d'une globale.
    d = projet(tmp_path / "initiales", {"Main": ([], [], [var("v1", "e", "État", "local", "e9"), var("v2", "t", "État[]", "local", ["e1", 3])])}, TYPES,
               globals=[{"id": "g1", "name": "repli", "type": "État", "default": 5}])
    code, out = cli("check", d)
    assert code == 1, out
    assert "La valeur initiale de la variable « e » n'est pas une valeur de l'énumération « État » (\"e9\")." in out, out
    assert "La valeur initiale de la variable « t » n'est pas une valeur de l'énumération « État » (3)." in out, out
    assert "La valeur initiale de la variable globale « repli » n'est pas une valeur de l'énumération « État » (5)." in out, out


# --- l'API des types ---------------------------------------------------------------------------------------------------------------

def test_api_des_types(tmp_path):
    """Une énumération s'enregistre avec les clusters, une valeur par ligne. Renommée, elle entraîne ce qui la
    désigne : variables, champs, globales, constantes, conversions, conditions. Encore employée, elle ne se retire pas."""
    d = make_project(str(tmp_path), {"Main": ([], [])})
    fichier = os.path.join(d, "types.json")
    with Server(workspace=str(tmp_path)) as srv:
        state = lambda: [p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "P"][0]
        poste = lambda types: srv.post("/api/project/types", {"project": "P", "types": types})
        assert poste(TYPES)[0] == 200
        assert state()["types"] == TYPES
        assert open(fichier, encoding="utf-8").read() == (
            '{\n  "format": 1,\n  "types": [\n    {\n'
            '      "id": "t2", "kind": "cluster", "name": "Voie",\n'
            '      "fields": [\n'
            '        {"id": "f1", "name": "numéro", "type": "u8", "default": 3},\n'
            '        {"id": "f2", "name": "état", "type": "État", "default": "e2"},\n'
            '        {"id": "f3", "name": "historique", "type": "État[]", "default": ["e1", "e3"]}\n'
            '      ]\n    },\n    {\n'
            '      "id": "t1", "kind": "enum", "name": "État", "description": "l\'état du banc",\n'
            '      "values": [\n'
            '        {"id": "e1", "name": "Arrêt", "value": 0},\n'
            '        {"id": "e2", "name": "Marche", "value": 1, "description": "le banc mesure"},\n'
            '        {"id": "e3", "name": "Défaut", "value": 5}\n'
            '      ]\n    }\n  ]\n}\n')

        V = lambda vid, name, value=0: {"id": vid, "name": name, "value": value}
        E = lambda values, name="Mode", tid="t9": {"id": tid, "kind": "enum", "name": name, "values": values}
        for bad, message in (
            ([dict(E([V("a", "A")]), kind="union")], "Cette version connaît trois sortes de types : le cluster, l'énumération et la classe."),
            ([E([])], "L'énumération « Mode » n'a aucune valeur : il lui en faut au moins une."),
            ([E([V("a", " ")])], "Une valeur de l'énumération « Mode » n'a pas de nom."),
            ([E([V("a", "A", 0), V("b", "A", 1)])], "Deux valeurs de l'énumération « Mode » portent le nom « A »."),
            ([E([V("a", "A", 0), V("a", "B", 1)])], "Un champ ou une valeur n'a pas d'identifiant, ou deux d'un même type ont le même."),
            ([E([V("a", "A", 2), V("b", "B", 2)])], "« A » et « B » (énumération « Mode ») valent tous deux 2 : chaque valeur a son entier."),
            ([E([V("a", "A", 2.5)])], "« A » (énumération « Mode ») doit valoir un entier de 32 bits."),
            ([E([V("a", "A", 4294967296)])], "« A » (énumération « Mode ») doit valoir un entier de 32 bits."),
            ([E([V("a", "Été", 0), V("b", "Ete", 1)])], "« Été » et « Ete » (énumération « Mode ») porteraient le même nom dans le code C++ (Ete)"),
            ([E([V("a", "A")], name="mode")], "« mode » ne convient pas : un nom de type commence par une majuscule"),
            ([E([V("a", "A")], name="Voie"), VOIE, ETAT], "Un type nommé « Voie » existe déjà dans ce projet."),
            ([VOIE], "Le type du champ « état » (« Voie ») n'est pas valide."),   # le cluster sans l'énumération de ses champs
        ):
            code, res = poste(bad)
            assert code == 400 and message in res["error"], (message, res)
        assert state()["types"] == TYPES

        # Un VI et une globale emploient « État » ; elle change de nom.
        vi = {"format": 18, "description": "", "variables": [var("v1", "e", "État", "local", "e3"), var("v2", "t", "État[]"), var("v3", "q", "queue<État>")],
              "diagram": {"nodes": [node("n1", "enum", 0, 0, type="État", value="e2"), node("n2", "toenum", 0, 100, type="État"),
                                    struct("n3", "case", 0, 200, 200, 100, frames=[([], [], {"values": ["e1"]}), ([], [], {"default": True})],
                                           selector="enum", type="État"),
                                    node("n4", "code", 0, 400, title="", text="", inputs=[{"id": "i1", "name": "e", "type": "État[]"}], outputs=[])],
                          "wires": [{"id": "w1", "from": ["n1", "out"], "to": ["n3", "sel"]}]}}
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": vi})[0] == 200
        assert srv.post("/api/project/globals", {"project": "P", "globals": [{"id": "g1", "name": "repli", "type": "État", "default": "e3"}]})[0] == 200
        code, res = poste([VOIE, dict(ETAT, name="Phase")])
        assert code == 200, res
        types = json.load(open(fichier, encoding="utf-8"))["types"]
        assert [t["name"] for t in types] == ["Voie", "Phase"] and [f["type"] for f in types[0]["fields"]] == ["u8", "Phase", "Phase[]"]
        saved = json.load(open(os.path.join(d, "Main.vi.json"), encoding="utf-8"))
        assert [v["type"] for v in saved["variables"]] == ["Phase", "Phase[]", "queue<Phase>"]
        nodes = {n["id"]: n for n in saved["diagram"]["nodes"]}
        assert [nodes[k]["props"]["type"] for k in ("n1", "n2", "n3")] == ["Phase"] * 3 and nodes["n4"]["props"]["inputs"][0]["type"] == "Phase[]"
        assert nodes["n1"]["props"]["value"] == "e2" and nodes["n3"]["frames"][0]["values"] == ["e1"]   # les valeurs gardent leur identifiant
        assert json.load(open(os.path.join(d, "globals.json"), encoding="utf-8"))["variables"][0]["type"] == "Phase"
        # Rien ne désigne plus l'ancien nom : la vérification ne trouve que les entrées laissées sans fil.
        code, out = cli("check", d)
        assert "énumération que le projet n'a pas" not in out and "n'a pas d'énumération" not in out and "type que le projet n'a pas" not in out, out
        assert [l for l in out.splitlines() if l.startswith("erreur") and "n'est pas câblée" not in l] == [], out

        # Encore employée, elle ne se retire pas : par un champ, par une globale, par un VI.
        phase = dict(ETAT, name="Phase")
        code, res = poste([VOIE])
        assert code == 400 and "n'est pas valide" in res["error"], res
        voie_seule = dict(VOIE, fields=[VOIE["fields"][0]])
        code, res = poste([voie_seule])
        assert code == 400 and res["error"] == "Le type « Phase » est encore employé par la variable globale « repli ».", res
        assert srv.post("/api/project/globals", {"project": "P", "globals": []})[0] == 200
        code, res = poste([voie_seule])
        assert code == 400 and res["error"] == "Le type « Phase » est encore employé par le VI « Main ».", res
        for garde in ("n1", "n2", "n3"):   # chacun des trois nœuds suffit à la retenir
            seul = dict(vi, variables=[], diagram={"nodes": [dict(n, props=dict(n["props"], type="Phase")) for n in vi["diagram"]["nodes"] if n["id"] == garde],
                                                   "wires": []})
            assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": seul})[0] == 200
            code, res = poste([voie_seule])
            assert code == 400 and "encore employé par le VI « Main »" in res["error"], (garde, res)
        assert srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": {"format": 18, "description": "", "diagram": {"nodes": [], "wires": []}}})[0] == 200
        assert poste([voie_seule])[0] == 200 and poste([phase])[0] == 200 and poste([])[0] == 200
        assert not os.path.exists(fichier)


def test_format_26(tmp_path):
    """La constante d'une énumération, « Vers l'énumération », une condition sur ses noms : le format 26. Une variable
    d'une énumération : le format 25, celui des types nommés."""
    d = types_json(make_project(str(tmp_path), {"Main": ([], [])}), TYPES)

    def lu():
        with open(os.path.join(d, "Main.vi.json"), encoding="utf-8") as f:
            return json.load(f)["format"]

    with Server(workspace=str(tmp_path)) as srv:
        save = lambda data: srv.post("/api/vi/save", {"project": "P", "vi": "Main", "data": dict({"format": 18, "description": ""}, **data)})[0]
        vide = {"nodes": [], "wires": []}
        assert save({"diagram": vide, "variables": [var("v1", "v", "État")]}) == 200 and lu() == 25
        for n in (node("n1", "enum", 0, 0, type="État", value="e1"), node("n1", "toenum", 0, 0, type="État"),
                  struct("n1", "case", 0, 0, 200, 100, frames=[([], [], {"values": ["e1"]}), ([], [], {"default": True})], selector="enum", type="État")):
            assert save({"diagram": {"nodes": [n], "wires": []}}) == 200 and lu() == 26, n
        n = struct("n1", "case", 0, 0, 200, 100, frames=[([], [], {"values": [1]}), ([], [], {"default": True})], selector="int")
        assert save({"diagram": {"nodes": [n], "wires": []}}) == 200 and lu() < 25


# --- la ligne de commande ------------------------------------------------------------------------------------------

def test_une_entree_du_programme(tmp_path):
    """Une entrée du VI principal qui est une énumération se donne par le nom de sa valeur, ou par l'entier qu'elle
    vaut ; l'aide dit ses valeurs ; une valeur qu'elle n'a pas est refusée."""
    nodes = [rd("n1", "v1", 40, 40), node("n2", "console.print", 300, 40), rd("n3", "v2", 40, 140), wr("n4", "v3", 300, 140)]
    wires = [wire(1, ("n1", "out"), ("n2", "x")), wire(2, ("n3", "out"), ("n4", "in"))]
    variables = [var("v1", "état", "État", "in", "e2"), var("v2", "mode", "État", "inout"), var("v3", "rendu", "État", "out")]
    d = projet(tmp_path, {"Main": (nodes, wires, variables)}, [ETAT])
    assert lance(d)[0] == ["Marche", "mode = Arrêt", "rendu = Arrêt"]
    assert lance(d, "--etat=Défaut")[0] == ["Défaut", "mode = Arrêt", "rendu = Arrêt"]
    assert lance(d, "--etat=5", "--mode=Marche")[0] == ["Défaut", "mode = Marche", "rendu = Marche"]
    for arg in ("--etat=Panne", "--etat=7", "--etat=marche", "--mode="):
        code, out = cli("run", d, "--", arg)
        assert code != 0 and f"{arg} : l'une de ces valeurs attendue : Arrêt, Marche, Défaut" in out, out
    code, out = cli("run", d, "--", "--help")
    assert "Usage : P [--etat=<valeur>] [--mode=<valeur>]" in out, out
    assert "--etat   état (énumération « État », défaut : Marche ; valeurs : Arrêt, Marche, Défaut)" in out, out
    assert "--mode   mode (énumération « État », défaut : Arrêt ; valeurs : Arrêt, Marche, Défaut)" in out, out
    main = generated(d, "main.cpp")
    assert 'const flt::Etat etat = args.get_enum("etat", flt::Etat::Marche, "Arrêt, Marche, Défaut");' in main, main
    assert 'flt::Etat mode = args.get_enum("mode", flt::Etat::Arret, "Arrêt, Marche, Défaut");' in main, main
    strict(d)


# --- l'exemple livré ------------------------------------------------------------------------------------------------

def test_exemple_trames(tmp_path):
    """DemoTrames : une trame de cinq octets (U8) contrôlée par une machine à états, dont l'état est une énumération
    et la condition a un cas par valeur ; la somme reboucle sur 8 bits ; la commande est décodée par « Vers
    l'énumération » et la donnée réunie en un mot de 16 bits."""
    import shutil
    from harness import ROOT
    d = str(tmp_path / "DemoTrames")
    shutil.copytree(os.path.join(ROOT, "examples", "DemoTrames"), d)
    code, out = cli("check", d)
    assert code == 0 and "aucune erreur" in out and "avertissement" not in out, out
    lignes, out = lance(d)
    assert lignes == ["Lecture", "Lecture", "Lecture", "Lecture", "Contrôle", "trame valide", "Fin",
                      "somme = 0x3E", "commande = Écrire", "connue = true", "donnée = 0xC864"], out
    # Le fichier des types est celui que l'outil écrirait lui-même : l'enregistrer par l'éditeur ne le change pas.
    with open(os.path.join(d, "types.json"), encoding="utf-8") as f:
        avant = f.read()
    with Server(workspace=str(tmp_path)) as srv:
        types = [p for p in srv.get("/api/state")[1]["projects"] if p["name"] == "DemoTrames"][0]["types"]
        assert srv.post("/api/project/types", {"project": "DemoTrames", "types": types})[0] == 200
        vi = srv.get("/api/vi?project=DemoTrames&vi=Main")[1]
    with open(os.path.join(d, "types.json"), encoding="utf-8") as f:
        assert f.read() == avant
    assert vi["format"] == 26
    cpp = generated(d)
    for ecriture in ("const std::vector<uint8_t> i32_array_T{0x02, 0xC8, 0x64, 0x10, 0x3E};", "flt::Etape reg_L1_s1 = flt::Etape::Lecture;",
                     "switch (reg_L1_s1) {", "case flt::Etape::Controle: {", "const uint8_t add_x2 = static_cast<uint8_t>(reg_L1_s3 + index_x1);",
                     "toenum_d2_out = flt::from_value(flrt::enum_key(index_d1), flt::Commande::Lire, toenum_d2_found);",
                     "const uint16_t shl_d4 = flrt::shift_left(to_u16_d3, 8);"):
        assert ecriture in cpp, ecriture
    types = generated(d, "fl_types.h")
    assert "enum class Etape : int32_t {" in types and "Remise_a_zero = 127,   // « Remise à zéro »" in types, types
    strict(d)
