// dll.cpp — les bibliothèques (DLL) d'un projet (0.49). Voir dll.h.
//
// Ce qu'un paramètre C devient, d'office (les réglages de la page le changent) :
//   un nombre, un booléen, une enum               une entrée ; BOOL, BOOLEAN, bool32 : un booléen
//   une struct par valeur                         une entrée cluster
//   const char*, const wchar_t*                   une chaîne d'entrée
//   char*, wchar_t*                               une chaîne de sortie, dans un tampon de la taille d'un paramètre voisin
//                                                 (« bufferSize »), sinon de 256 caractères
//   const T* (nombres), T nom[]                   un tableau d'entrée ; non const : un tableau de sortie
//   T* (nombre, enum, adresse)                    une valeur de sortie
//   S* (struct)                                   un cluster d'entrée et de sortie ; const : d'entrée
//   T** (HANDLE*, void**)                         une adresse de sortie
//   void*, pointeur de fonction, struct opaque    une adresse (u64), comme dans LabVIEW
//   const void*                                   des octets d'entrée (u8[])
// Les annotations SAL (_In_, _Out_, _Inout_, _Out_writes_(n)…) priment sur ces choix. Un entier qui suit un tableau
// d'entrée et dont le nom dit une taille (« count », « len », « nSamples »…) se calcule seul : la longueur du tableau.
//
// Une struct devient un cluster si chacun de ses champs se traduit : nombres, booléens, enum, adresses (tout pointeur),
// tableaux de taille fixe (char nom[16] est une chaîne), struct imbriquées. Une union, un champ de bits, un tableau à
// plusieurs dimensions l'écartent, et avec elle les fonctions qui la passent autrement que par une adresse.

#include "dll.h"

#include <algorithm>
#include <cstdlib>
#include <functional>
#include <set>
#include <system_error>

#include "analysis.h"

namespace fl {

using cdecl::Kind;
using cdecl::TypeRef;

const char* const kDllDir = "dll";
const int kDllFormat = 1;
const char* const kDllCategory = "Bibliothèques";

namespace {

const std::size_t kNoDecl = static_cast<std::size_t>(-1);

bool oneOf(const std::string& s, std::initializer_list<const char*> list)
{
    for (const char* x : list)
        if (s == x) return true;
    return false;
}

std::string lower(std::string s)
{
    for (char& c : s)
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    return s;
}

// Un nom qui dit une taille : « count », « bufferSize », « dwBytesToRead », « nSamples », « cchName ».
bool sizeName(const std::string& name)
{
    const std::string l = lower(name);
    for (const char* w : {"size", "len", "count", "cnt", "max", "num", "nb", "taille", "capacity", "bytes", "elem", "items", "samples", "nombre"})
        if (l.find(w) != std::string::npos) return true;
    if (name == "n" || l == "cch" || l == "cb" || l == "len" || l == "size") return true;
    for (const char* p : {"n", "cb", "cch", "dw"}) {
        const std::string x = p;
        if (name.size() > x.size() && name.compare(0, x.size(), x) == 0 && name[x.size()] >= 'A' && name[x.size()] <= 'Z' &&
            (x != "dw" || l.find("size") != std::string::npos || l.find("len") != std::string::npos || l.find("count") != std::string::npos))
            return true;
    }
    return false;
}

bool boolNamed(const cdecl::Type& t)
{
    for (const std::string& n : t.names)
        if (oneOf(n, {"BOOL", "BOOLEAN", "bool32", "BOOL32", "Bool32", "boolean_t"})) return true;
    return false;
}

bool isScalar(Kind k)
{
    return k == Kind::Int || k == Kind::Bool || k == Kind::Float || k == Kind::Char || k == Kind::WChar || k == Kind::Enum;
}

std::string intPin(int bytes, bool isSigned)
{
    switch (bytes) {
        case 1: return isSigned ? "i8" : "u8";
        case 2: return isSigned ? "i16" : "u16";
        case 8: return isSigned ? "i64" : "u64";
        default: return isSigned ? "i32" : "u32";
    }
}

// Le nom Filaire d'un type C : une majuscule d'abord (« div_t » donne « Div_t »).
std::string filaireTypeName(const std::string& cname)
{
    std::string n = cname;
    while (!n.empty() && n[0] == '_') n.erase(0, 1);
    if (n.empty()) return std::string();
    if (n[0] >= 'a' && n[0] <= 'z') n[0] = static_cast<char>(n[0] - 'a' + 'A');
    if (n[0] >= '0' && n[0] <= '9') n = "T" + n;
    if (n.size() > 60) n = n.substr(0, 60);
    return isTypeName(n) ? n : std::string();
}

std::string fieldId(const std::string& cname)
{
    if (cname == "o" || cname == "out" || cname == "T") return cname + "_";
    return cname;
}

std::string elemName(DllElem e)
{
    switch (e) {
        case DllElem::Bool: return "bool";
        case DllElem::Enum: return "enum";
        case DllElem::Cluster: return "cluster";
        case DllElem::Address: return "address";
        default: return "number";
    }
}

std::string wayName(DllWay w)
{
    switch (w) {
        case DllWay::Value: return "value";
        case DllWay::PtrIn: return "ptr-in";
        case DllWay::PtrOut: return "ptr-out";
        case DllWay::PtrInOut: return "ptr-inout";
        case DllWay::ArrayIn: return "array-in";
        case DllWay::ArrayOut: return "array-out";
        case DllWay::ArrayInOut: return "array-inout";
        case DllWay::StringIn: return "string-in";
        case DllWay::StringOut: return "string-out";
        case DllWay::StringInOut: return "string-inout";
        default: return "auto";
    }
}

bool isInputWay(DllWay w)
{
    return w == DllWay::Value || w == DllWay::PtrIn || w == DllWay::PtrInOut || w == DllWay::ArrayIn || w == DllWay::ArrayInOut ||
           w == DllWay::StringIn || w == DllWay::StringInOut;
}
bool isOutputWay(DllWay w)
{
    return w == DllWay::PtrOut || w == DllWay::PtrInOut || w == DllWay::ArrayOut || w == DllWay::ArrayInOut || w == DllWay::StringOut ||
           w == DllWay::StringInOut;
}
bool isBufferWay(DllWay w) { return w == DllWay::ArrayOut || w == DllWay::ArrayInOut || w == DllWay::StringOut || w == DllWay::StringInOut; }

// --- Traduction des types ---------------------------------------------------------------------------------------------

class Mapper {
public:
    Mapper(DllLibrary& lib, const std::set<std::string>& taken) : lib_(lib), taken_(taken) {}

    // Le cluster d'une struct de l'en-tête ; vide, avec la raison, si elle ne se traduit pas.
    std::string recordType(int index, std::string& why)
    {
        const auto memo = memo_.find(index);
        if (memo != memo_.end()) {
            why = memo->second.second;
            return memo->second.first;
        }
        if (busy_.count(index)) {
            why = "elle se contient elle-même";
            return std::string();
        }
        busy_.insert(index);
        std::string reason;
        const std::string name = buildRecord(index, reason);
        busy_.erase(index);
        memo_[index] = {name, reason};
        why = reason;
        return name;
    }

    // L'énumération d'une enum de l'en-tête ; vide si elle ne se traduit pas (sans nom, ou des valeurs hors de 32 bits).
    std::string enumType(int index)
    {
        const auto memo = enumMemo_.find(index);
        if (memo != enumMemo_.end()) return memo->second;
        const cdecl::EnumDef& e = lib_.header.enums[static_cast<std::size_t>(index)];
        std::string name = e.complete && !e.values.empty() ? filaireTypeName(e.name) : std::string();
        for (const cdecl::Enumerator& v : e.values)
            if (v.value < -2147483648LL || v.value > 2147483647LL) name.clear();
        if (!name.empty() && (taken_.count(name) || used_.count(name))) name.clear();
        if (!name.empty()) {
            TypeDef td;
            td.id = "dll:" + lib_.def.name + ":" + e.name;
            td.kind = "enum";
            td.name = name;
            td.library = lib_.def.name;
            td.description = e.comment;
            std::set<long long> seen;
            for (const cdecl::Enumerator& v : e.values) {
                // Deux noms d'une même valeur : le premier seul (le C++ généré en fait les cas d'un switch).
                if (!seen.insert(v.value).second) continue;
                TypeValue tv;
                tv.id = v.name;
                tv.name = v.name;
                tv.value = v.value;
                td.values.push_back(tv);
            }
            pendingTypes_[name] = td;
            used_.insert(name);
            lib_.enumTypes[index] = name;
        }
        enumMemo_[index] = name;
        return name;
    }

    // Le type Filaire d'une valeur simple.
    std::string scalarPin(const cdecl::Type& t, bool asBool)
    {
        if (asBool || t.kind == Kind::Bool) return "bool";
        switch (t.kind) {
            case Kind::Char: return "i8";
            case Kind::WChar: return "u16";
            case Kind::Float: return t.bytes == 4 ? "f32" : "f64";
            case Kind::Enum: {
                const std::string e = enumType(t.index);
                return e.empty() ? intPin(t.bytes, t.isSigned) : e;
            }
            default: return intPin(t.bytes, t.isSigned);
        }
    }

    DllElem scalarElem(const cdecl::Type& t, bool asBool)
    {
        if (asBool || t.kind == Kind::Bool) return DllElem::Bool;
        if (t.kind == Kind::Enum && !enumType(t.index).empty()) return DllElem::Enum;
        return DllElem::Number;
    }

    // Le type tel que le C++ généré l'écrit ; vide, avec la raison, s'il ne s'écrit pas.
    std::string spell(const TypeRef& t, std::string& why)
    {
        const cdecl::Type& x = *t;
        switch (x.kind) {
            case Kind::Void:
            case Kind::Bool:
            case Kind::Int:
            case Kind::Char:
            case Kind::WChar:
            case Kind::Float:
            case Kind::Enum: return x.spelling;
            case Kind::Record: {
                std::string w;
                if (recordType(x.index, w).empty()) {
                    why = "la struct « " + recordName(x.index) + " » ne se traduit pas" + (w.empty() ? "" : " : " + w);
                    return std::string();
                }
                return lib_.recordIdents[x.index];
            }
            case Kind::Pointer: {
                const cdecl::Type& to = *x.target;
                if (to.kind == Kind::Function) return "void*";
                if (to.kind == Kind::Record) {
                    std::string w;
                    if (recordType(to.index, w).empty()) return std::string(to.isConst ? "const void*" : "void*");
                }
                if (to.kind == Kind::Unknown) {
                    why = "le type « " + to.unknown + " » n'est pas défini dans l'en-tête";
                    return std::string();
                }
                if (to.kind == Kind::Array) {
                    why = "un pointeur vers un tableau n'est pas pris en charge";
                    return std::string();
                }
                const std::string inner = spell(x.target, why);
                if (inner.empty()) return std::string();
                if (to.kind == Kind::Pointer) return inner + (to.isConst ? " const*" : "*");
                return (to.isConst ? "const " : "") + inner + "*";
            }
            case Kind::Array: why = "un tableau n'est pas attendu ici"; return std::string();
            case Kind::Function: why = "une fonction n'est pas attendue ici"; return std::string();
            default: why = "le type « " + x.unknown + " » n'est pas défini dans l'en-tête"; return std::string();
        }
    }

    std::string recordName(int index) const
    {
        const cdecl::Record& r = lib_.header.records[static_cast<std::size_t>(index)];
        return !r.name.empty() ? r.name : r.tag.empty() ? std::string("(sans nom)") : r.tag;
    }

    // Les types qu'emploient les fonctions cochées, une fois toutes traduites.
    void collectTypes()
    {
        std::set<std::string> needed;
        std::function<void(const std::string&)> need = [&](const std::string& pinType) {
            std::string n = pinType;
            while (n.size() > 2 && n.compare(n.size() - 2, 2, "[]") == 0) n.erase(n.size() - 2);
            const auto it = pendingTypes_.find(n);
            if (it == pendingTypes_.end() || !needed.insert(n).second) return;
            for (const TypeField& f : it->second.fields) need(f.type);
        };
        for (const DllFunction& f : lib_.functions) {
            if (!f.enabled || !f.ok) continue;
            for (const DllArg& a : f.args) need(a.pinType);
            if (f.hasResult) need(f.result.pinType);
        }
        // Dans l'ordre où l'en-tête les déclare : les clusters dans l'ordre de leurs struct, puis les énumérations.
        for (std::size_t i = 0; i < lib_.header.records.size(); ++i) {
            const auto it = lib_.recordTypes.find(static_cast<int>(i));
            if (it != lib_.recordTypes.end() && needed.count(it->second)) lib_.types.push_back(pendingTypes_[it->second]);
        }
        for (std::size_t i = 0; i < lib_.header.enums.size(); ++i) {
            const auto it = lib_.enumTypes.find(static_cast<int>(i));
            if (it != lib_.enumTypes.end() && needed.count(it->second)) lib_.types.push_back(pendingTypes_[it->second]);
        }
        // L'ordre des struct C dans l'en-tête généré : une struct après celles qu'elle contient.
        std::set<int> done;
        std::function<void(int)> place = [&](int index) {
            if (done.count(index)) return;
            done.insert(index);
            for (const cdecl::Field& f : lib_.header.records[static_cast<std::size_t>(index)].fields) {
                TypeRef t = f.type;
                while (t->kind == Kind::Array) t = t->target;
                if (t->kind == Kind::Record && lib_.recordTypes.count(t->index)) place(t->index);
            }
            lib_.recordOrder.push_back(index);
        };
        for (std::size_t i = 0; i < lib_.header.records.size(); ++i) {
            const auto it = lib_.recordTypes.find(static_cast<int>(i));
            if (it != lib_.recordTypes.end() && needed.count(it->second)) place(static_cast<int>(i));
        }
    }

private:
    std::string buildRecord(int index, std::string& why)
    {
        const cdecl::Record& r = lib_.header.records[static_cast<std::size_t>(index)];
        if (r.isUnion) {
            why = "une union n'est pas encore prise en charge";
            return std::string();
        }
        if (!r.complete) {
            why = "ses champs ne sont pas dans l'en-tête";
            return std::string();
        }
        if (r.fields.empty()) {
            why = "elle n'a aucun champ";
            return std::string();
        }
        const std::string name = filaireTypeName(r.name.empty() ? r.tag : r.name);
        if (name.empty()) {
            why = "elle n'a pas de nom";
            return std::string();
        }
        if (taken_.count(name)) {
            why = "un type du projet porte déjà le nom « " + name + " »";
            return std::string();
        }
        if (used_.count(name)) {
            why = "un autre type de la bibliothèque porte déjà le nom « " + name + " »";
            return std::string();
        }
        TypeDef td;
        td.id = "dll:" + lib_.def.name + ":" + (r.name.empty() ? r.tag : r.name);
        td.kind = "cluster";
        td.name = name;
        td.library = lib_.def.name;
        td.description = r.comment;
        std::set<std::string> ids;
        for (const cdecl::Field& f : r.fields) {
            if (f.name.empty()) {
                why = "un champ sans nom (struct ou union imbriquée) n'est pas pris en charge";
                return std::string();
            }
            if (f.bits >= 0) {
                why = "le champ de bits « " + f.name + " » n'est pas pris en charge";
                return std::string();
            }
            std::string w;
            const std::string pt = fieldPin(f.type, w);
            if (pt.empty()) {
                why = "le champ « " + f.name + " » : " + w;
                return std::string();
            }
            TypeField tf;
            tf.id = fieldId(f.name);
            if (!ids.insert(tf.id).second) tf.id += "_2";
            tf.name = f.name;
            tf.type = pt;
            td.fields.push_back(tf);
        }
        used_.insert(name);
        pendingTypes_[name] = td;
        lib_.recordTypes[index] = name;
        std::string ident = "C_" + cppIdent(r.name.empty() ? r.tag : r.name, "struct");
        for (int k = 2; idents_.count(ident); ++k) ident = "C_" + cppIdent(r.name.empty() ? r.tag : r.name, "struct") + "_" + std::to_string(k);
        idents_.insert(ident);
        lib_.recordIdents[index] = ident;
        return name;
    }

    std::string fieldPin(const TypeRef& t, std::string& why)
    {
        const cdecl::Type& x = *t;
        if (isScalar(x.kind)) return scalarPin(x, x.kind == Kind::Int && boolNamed(x));
        switch (x.kind) {
            case Kind::Pointer: return "u64";
            case Kind::Array: {
                if (x.count <= 0) {
                    why = "un tableau sans taille n'est pas pris en charge";
                    return std::string();
                }
                const cdecl::Type& e = *x.target;
                if (e.kind == Kind::Char || e.kind == Kind::WChar) return "string";
                if (e.kind == Kind::Array) {
                    why = "un tableau à plusieurs dimensions n'est pas pris en charge";
                    return std::string();
                }
                const std::string inner = fieldPin(x.target, why);
                return inner.empty() ? std::string() : inner + "[]";
            }
            case Kind::Record: {
                std::string w;
                const std::string n = recordType(x.index, w);
                if (n.empty()) why = "la struct « " + recordName(x.index) + " » ne se traduit pas" + (w.empty() ? "" : " (" + w + ")");
                return n;
            }
            case Kind::Unknown: why = "le type « " + x.unknown + " » n'est pas défini dans l'en-tête"; return std::string();
            default: why = "ce type n'est pas pris en charge dans une struct"; return std::string();
        }
    }

    DllLibrary& lib_;
    const std::set<std::string>& taken_;
    std::set<std::string> used_;
    std::set<std::string> idents_;
    std::map<int, std::pair<std::string, std::string>> memo_;
    std::map<int, std::string> enumMemo_;
    std::set<int> busy_;
    std::map<std::string, TypeDef> pendingTypes_;
};

// --- Traduction des fonctions --------------------------------------------------------------------------------------------

std::string salKind(const std::string& sal)
{
    // « in », « out », « inout » ; « array » s'ajoute pour _In_reads_, _Out_writes_, _Inout_updates_ ; « ptr » pour _Outptr_.
    if (sal.empty()) return std::string();
    const std::string l = lower(sal);
    std::string dir;
    if (l.find("inout") != std::string::npos || l.find("_updates") != std::string::npos) dir = "inout";
    else if (l.find("_out") == 0 || l.find("__out") == 0 || l.find("_com_outptr") == 0 || l.find("_deref_out") != std::string::npos) dir = "out";
    else if (l.find("_in") == 0 || l.find("__in") == 0) dir = "in";
    else return std::string();
    const bool array = l.find("reads") != std::string::npos || l.find("writes") != std::string::npos || l.find("updates") != std::string::npos ||
                       l.find("ecount") != std::string::npos || l.find("bcount") != std::string::npos;
    return dir + (array ? "-array" : "");
}

// Le premier nom d'un argument SAL (« dwBytesToRead », « *pcb » donne « pcb »).
std::string salName(const std::string& arg)
{
    std::string n;
    for (const char c : arg) {
        if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_' || (!n.empty() && c >= '0' && c <= '9')) n += c;
        else if (!n.empty()) break;
    }
    return n;
}

class FunctionMapper {
public:
    FunctionMapper(DllLibrary& lib, Mapper& m) : lib_(lib), m_(m) {}

    void map(DllFunction& f, const cdecl::Function& decl, const DllFunctionDef* def)
    {
        f.name = decl.name;
        switch (decl.call) {
            case cdecl::Call::Cdecl: f.call = "cdecl"; break;
            case cdecl::Call::Stdcall: f.call = "stdcall"; break;
            case cdecl::Call::Fastcall: f.call = "fastcall"; break;
            case cdecl::Call::Vectorcall: fail(f, "la convention __vectorcall n'est pas prise en charge"); return;
            case cdecl::Call::Thiscall: fail(f, "la convention __thiscall (une méthode C++) n'est pas prise en charge"); return;
            default: f.call = lib_.def.convention == "stdcall" ? "stdcall" : ""; break;
        }
        if (decl.variadic) {
            fail(f, "les arguments variables (« ... ») ne sont pas pris en charge");
            return;
        }
        std::set<std::string> ids{"ICI", "result"};
        const auto unique = [&](std::string id) {
            if (id == "ICI" || id == "result") id += "_";
            const std::string base = id;
            for (int k = 2; !ids.insert(id).second; ++k) id = base + "_" + std::to_string(k);
            return id;
        };
        // Les noms des paramètres, pour les réglages qui en désignent un autre.
        std::vector<std::string> names;
        for (std::size_t i = 0; i < decl.params.size(); ++i) {
            const std::string n = decl.params[i].name.empty() ? "p" + std::to_string(i + 1) : decl.params[i].name;
            names.push_back(n);
        }
        for (std::size_t i = 0; i < decl.params.size(); ++i) {
            const cdecl::Param& p = decl.params[i];
            DllArg a;
            a.cname = names[i];
            const DllParamOptions* stored = nullptr;
            if (def) {
                const auto it = def->params.find(a.cname);
                if (it != def->params.end()) stored = &it->second;
            }
            std::string why;
            if (!param(a, p, i, names, decl, stored, f.args, why)) {
                fail(f, "le paramètre « " + a.cname + " » : " + why);
                return;
            }
            if (isInputWay(a.way)) a.inPin = unique(a.cname);
            if (isOutputWay(a.way)) a.outPin = unique(a.cname + "_out");
            f.args.push_back(a);
        }
        // Les réglages qui désignent un autre paramètre : il doit exister, et avoir la bonne forme.
        for (DllArg& a : f.args) {
            std::string why;
            if (!checkRefs(a, f.args, why)) {
                fail(f, "le paramètre « " + a.cname + " » : " + why);
                return;
            }
        }
        // Le résultat.
        const cdecl::Type& r = *decl.result;
        f.checkChoices = {""};
        if (r.kind != Kind::Void) {
            std::string why;
            if (!result(f, decl, def, why)) {
                fail(f, "le résultat : " + why);
                return;
            }
        }
        f.check = def ? def->check : std::string();
        if (!f.check.empty() && std::find(f.checkChoices.begin(), f.checkChoices.end(), f.check) == f.checkChoices.end()) {
            f.notes.push_back("le contrôle « " + f.check + " » ne convient pas à ce résultat : il est ignoré");
            f.check.clear();
        }
        f.ok = true;
    }

private:
    static void fail(DllFunction& f, const std::string& why)
    {
        f.ok = false;
        f.why = why;
    }

    // Un paramètre. Les réglages enregistrés priment sur les choix d'office, s'ils conviennent.
    bool param(DllArg& a, const cdecl::Param& p, std::size_t i, const std::vector<std::string>& names, const cdecl::Function& decl,
               const DllParamOptions* stored, const std::vector<DllArg>& before, std::string& why)
    {
        const TypeRef& t = p.type;
        const cdecl::Type& x = *t;
        DllParamOptions s = stored ? *stored : DllParamOptions();
        a.ctype = m_.spell(t, why);
        if (a.ctype.empty()) return false;
        const std::string sal = salKind(p.sal);
        const std::string salArg = salName(p.salArg);

        if (isScalar(x.kind)) {
            const bool canBool = x.kind == Kind::Int || x.kind == Kind::Char;
            a.asChoices = canBool ? std::vector<std::string>{"number", "bool"} : std::vector<std::string>{x.kind == Kind::Bool ? "bool" : "number"};
            a.canAuto = x.kind == Kind::Int || x.kind == Kind::Char;
            std::string as = canBool && boolNamed(x) ? "bool" : (x.kind == Kind::Bool ? "bool" : "number");
            if (!s.as.empty() && std::find(a.asChoices.begin(), a.asChoices.end(), s.as) != a.asChoices.end()) as = s.as;
            // Calculé d'office : la longueur du tableau d'entrée qui le précède, si son nom dit une taille — sauf s'il est déjà la
            // taille d'un tampon de sortie qui le précède (strncpy(dest, source, count) : count est la taille de dest).
            std::string autoValue;
            bool sizes = false;
            for (const DllArg& b : before) sizes = sizes || (isBufferWay(b.way) && b.size == a.cname);
            if (a.canAuto && as == "number" && !before.empty() && sizeName(a.cname) && !sizes) {
                const DllArg& prev = before.back();
                if (prev.way == DllWay::ArrayIn || prev.way == DllWay::StringIn) autoValue = "len:" + prev.cname;
            }
            // Réglé : « none », pas de calcul ; « len:p », « size:p ».
            if (stored && a.canAuto && !stored->autoValue.empty()) autoValue = stored->autoValue == "none" ? std::string() : stored->autoValue;
            a.elem = m_.scalarElem(x, as == "bool");
            a.pinType = m_.scalarPin(x, as == "bool");
            a.elemC = a.ctype;
            a.effective.as = as;
            if (!autoValue.empty() && as == "number") {
                a.way = DllWay::Auto;
                a.autoValue = autoValue;
                a.effective.autoValue = autoValue;
            } else {
                a.way = DllWay::Value;
            }
            return true;
        }
        if (x.kind == Kind::Record) {
            std::string w;
            const std::string name = m_.recordType(x.index, w);
            if (name.empty()) {
                why = "la struct « " + m_.recordName(x.index) + " » ne se traduit pas" + (w.empty() ? "" : " : " + w);
                return false;
            }
            a.way = DllWay::Value;
            a.elem = DllElem::Cluster;
            a.pinType = name;
            a.elemC = a.ctype;
            a.asChoices = {"value"};
            a.effective.as = "value";
            return true;
        }
        if (x.kind != Kind::Pointer) {
            why = "ce type n'est pas pris en charge";
            return false;
        }
        const cdecl::Type& to = *x.target;
        a.constTarget = to.isConst;
        const auto address = [&]() {
            a.way = DllWay::Value;
            a.elem = DllElem::Address;
            a.pinType = "u64";
            a.elemC = a.ctype;
            a.effective.as = "address";
        };
        if (to.kind == Kind::Function) {
            a.asChoices = {"address"};
            address();
            return true;
        }
        if (to.kind == Kind::Unknown) {
            why = "le type « " + to.unknown + " » n'est pas défini dans l'en-tête";
            return false;
        }
        // Les chaînes : char*, wchar_t*.
        if (to.kind == Kind::Char || to.kind == Kind::WChar) {
            a.wide = to.kind == Kind::WChar;
            a.asChoices = {"string", "array", "address"};
            a.dirChoices = to.isConst ? std::vector<std::string>{"in"} : std::vector<std::string>{"out", "in", "inout"};
            std::string as = choose(s.as, a.asChoices, "string");
            std::string dir = to.isConst ? "in" : sal.compare(0, 2, "in") == 0 && sal.compare(0, 5, "inout") != 0 ? "in" : sal.compare(0, 5, "inout") == 0 ? "inout" : "out";
            dir = choose(s.dir, a.dirChoices, dir);
            a.elemC = a.wide ? "wchar_t" : "char";
            if (as == "address") {
                address();
                return true;
            }
            a.effective.as = as;
            a.effective.dir = dir;
            if (as == "string") {
                a.encoded = !a.wide;
                const std::string enc = s.encoding.empty() ? lib_.def.encoding : s.encoding;
                a.ansi = !a.wide && enc == "ansi";
                if (a.encoded) a.effective.encoding = enc;
                a.pinType = "string";
                a.way = dir == "in" ? DllWay::StringIn : dir == "inout" ? DllWay::StringInOut : DllWay::StringOut;
            } else {
                a.elem = DllElem::Number;
                a.pinType = a.wide ? "u16[]" : "i8[]";
                a.way = dir == "in" ? DllWay::ArrayIn : dir == "inout" ? DllWay::ArrayInOut : DllWay::ArrayOut;
            }
            if (isBufferWay(a.way)) sizeOf(a, s, i, names, decl, salArg, a.way == DllWay::StringOut || a.way == DllWay::StringInOut ? "256" : "");
            return true;
        }
        // void* et const void* : une adresse, ou des octets.
        if (to.kind == Kind::Void) {
            a.asChoices = {"address", "bytes"};
            a.dirChoices = to.isConst ? std::vector<std::string>{"in"} : std::vector<std::string>{"in", "out", "inout"};
            std::string as = to.isConst ? "bytes" : (sal.find("array") != std::string::npos ? "bytes" : "address");
            as = choose(s.as, a.asChoices, as);
            if (as == "address") {
                address();
                return true;
            }
            std::string dir = to.isConst ? "in" : sal.compare(0, 5, "inout") == 0 ? "inout" : sal.compare(0, 2, "in") == 0 ? "in" : sal.empty() ? "in" : "out";
            dir = choose(s.dir, a.dirChoices, dir);
            a.bytes = true;
            a.elem = DllElem::Number;
            a.elemC = "unsigned char";
            a.pinType = "u8[]";
            a.effective.as = "bytes";
            a.effective.dir = dir;
            a.way = dir == "in" ? DllWay::ArrayIn : dir == "inout" ? DllWay::ArrayInOut : DllWay::ArrayOut;
            if (isBufferWay(a.way)) sizeOf(a, s, i, names, decl, salArg, "");
            return true;
        }
        // Un pointeur vers une struct : un cluster (ou un tableau de clusters), ou une adresse si elle ne se traduit pas.
        if (to.kind == Kind::Record) {
            std::string w;
            const std::string name = m_.recordType(to.index, w);
            if (name.empty()) {
                a.asChoices = {"address"};
                address();
                a.effective.as = "address";
                if (!m_.recordName(to.index).empty() && lib_.header.records[static_cast<std::size_t>(to.index)].complete)
                    notes_.push_back("« " + a.cname + " » passe par son adresse : la struct « " + m_.recordName(to.index) + " » ne se traduit pas (" + w + ")");
                return true;
            }
            a.asChoices = {"value", "array", "address"};
            a.dirChoices = to.isConst ? std::vector<std::string>{"in"} : std::vector<std::string>{"inout", "in", "out"};
            std::string as = p.fromArray || sal.find("array") != std::string::npos ? "array" : "value";
            as = choose(s.as, a.asChoices, as);
            if (as == "address") {
                address();
                return true;
            }
            std::string dir = to.isConst ? "in" : sal.compare(0, 5, "inout") == 0 ? "inout" : sal.compare(0, 3, "out") == 0 ? "out" : sal.compare(0, 2, "in") == 0 ? "in" : (as == "array" ? "out" : "inout");
            dir = choose(s.dir, a.dirChoices, dir);
            a.elem = DllElem::Cluster;
            a.elemC = lib_.recordIdents[to.index];
            a.effective.as = as;
            a.effective.dir = dir;
            if (as == "value") {
                a.pinType = name;
                a.way = dir == "in" ? DllWay::PtrIn : dir == "out" ? DllWay::PtrOut : DllWay::PtrInOut;
            } else {
                a.pinType = name + "[]";
                a.way = dir == "in" ? DllWay::ArrayIn : dir == "out" ? DllWay::ArrayOut : DllWay::ArrayInOut;
                if (isBufferWay(a.way)) sizeOf(a, s, i, names, decl, salArg, "");
            }
            return true;
        }
        // Un pointeur vers un nombre, un booléen, une enum, ou vers une adresse (T**).
        if (isScalar(to.kind) || to.kind == Kind::Pointer) {
            const bool isAddr = to.kind == Kind::Pointer;
            a.asChoices = {"value", "array", "address"};
            a.dirChoices = to.isConst ? std::vector<std::string>{"in"} : std::vector<std::string>{"out", "inout", "in"};
            std::string as = isAddr ? "value" : (p.fromArray || to.isConst || sal.find("array") != std::string::npos) ? "array" : "value";
            if (sal.compare(0, 2, "in") == 0 && sal.find("array") == std::string::npos && !p.fromArray && !to.isConst) as = "value";
            as = choose(s.as, a.asChoices, as);
            if (as == "address") {
                address();
                return true;
            }
            std::string dir = to.isConst ? "in" : sal.compare(0, 5, "inout") == 0 ? "inout" : sal.compare(0, 2, "in") == 0 ? "in" : "out";
            dir = choose(s.dir, a.dirChoices, dir);
            const bool asBool = !isAddr && to.kind == Kind::Int && boolNamed(to);
            if (isAddr) {
                std::string w2;
                a.elemC = m_.spell(x.target, w2);
                if (a.elemC.empty()) a.elemC = "void*";
                a.elem = DllElem::Address;
                a.pinType = "u64";
            } else {
                a.elemC = to.spelling;
                a.elem = m_.scalarElem(to, asBool);
                a.pinType = m_.scalarPin(to, asBool);
            }
            a.effective.as = as;
            a.effective.dir = dir;
            if (as == "value") {
                a.way = dir == "in" ? DllWay::PtrIn : dir == "out" ? DllWay::PtrOut : DllWay::PtrInOut;
            } else {
                a.pinType += "[]";
                a.way = dir == "in" ? DllWay::ArrayIn : dir == "out" ? DllWay::ArrayOut : DllWay::ArrayInOut;
                if (isBufferWay(a.way)) sizeOf(a, s, i, names, decl, salArg, "");
            }
            return true;
        }
        why = "ce pointeur n'est pas pris en charge";
        return false;
    }

    static std::string choose(const std::string& wanted, const std::vector<std::string>& choices, const std::string& fallback)
    {
        if (!wanted.empty() && std::find(choices.begin(), choices.end(), wanted) != choices.end()) return wanted;
        return fallback;
    }

    // La taille d'un tampon de sortie : réglée, dite par SAL, un paramètre voisin dont le nom dit une taille, ou par défaut.
    void sizeOf(DllArg& a, const DllParamOptions& s, std::size_t i, const std::vector<std::string>& names, const cdecl::Function& decl,
                const std::string& salArg, const std::string& fallback)
    {
        a.sized = true;
        std::string size = s.size;
        if (size.empty() && !salArg.empty() && std::find(names.begin(), names.end(), salArg) != names.end()) size = salArg;
        if (size.empty()) {
            for (std::size_t k = i + 1; k < decl.params.size() && k <= i + 2; ++k) {
                const cdecl::Type& t = *decl.params[k].type;
                if ((t.kind == Kind::Int || t.kind == Kind::Char) && sizeName(names[k])) {
                    size = names[k];
                    break;
                }
            }
        }
        if (size.empty() && a.way == DllWay::ArrayInOut) size = "len:" + a.cname;
        if (size.empty()) size = fallback.empty() ? "256" : fallback;
        a.size = size;
        a.effective.size = size;
    }

    // Les réglages qui désignent un autre paramètre.
    bool checkRefs(DllArg& a, std::vector<DllArg>& args, std::string& why)
    {
        const auto find = [&](const std::string& n) -> DllArg* {
            for (DllArg& b : args)
                if (b.cname == n) return &b;
            return nullptr;
        };
        if (!a.size.empty() && isBufferWay(a.way)) {
            long long fixed = 0;
            if (startsWith(a.size, "len:")) {
                DllArg* b = find(a.size.substr(4));
                if (!b || !(b->way == DllWay::ArrayIn || b->way == DllWay::StringIn || b->way == DllWay::ArrayInOut || b->way == DllWay::StringInOut)) {
                    why = "la taille « " + a.size + " » désigne autre chose qu'un tableau ou une chaîne d'entrée";
                    return false;
                }
            } else if (isPlainIdent(a.size) && !(a.size[0] >= '0' && a.size[0] <= '9')) {
                DllArg* b = find(a.size);
                if (!b || b->way != DllWay::Value || b->elem != DllElem::Number || !(b->pinType[0] == 'i' || b->pinType[0] == 'u')) {
                    why = "la taille « " + a.size + " » désigne autre chose qu'un entier d'entrée";
                    return false;
                }
            } else {
                char* end = nullptr;
                fixed = std::strtoll(a.size.c_str(), &end, 10);
                if (!end || *end != '\0' || fixed <= 0 || fixed > 100000000) {
                    why = "la taille « " + a.size + " » n'est ni un nombre positif, ni le nom d'un paramètre entier";
                    return false;
                }
            }
        }
        if (a.way == DllWay::Auto) {
            const std::string kind = a.autoValue.substr(0, a.autoValue.find(':'));
            DllArg* b = a.autoValue.find(':') == std::string::npos ? nullptr : find(a.autoValue.substr(a.autoValue.find(':') + 1));
            const bool fits = b && ((kind == "len" && (b->way == DllWay::ArrayIn || b->way == DllWay::StringIn || b->way == DllWay::ArrayInOut ||
                                                       b->way == DllWay::StringInOut)) ||
                                    (kind == "size" && isBufferWay(b->way)));
            if (!fits) {
                why = "« " + a.autoValue + " » ne désigne pas " + (kind == "size" ? "un tampon de sortie" : "un tableau ou une chaîne d'entrée");
                return false;
            }
            if (kind == "size" && b->size == a.cname) {
                why = "il donne la taille de « " + b->cname + " », qui la tient de lui";
                return false;
            }
        }
        return true;
    }

    bool result(DllFunction& f, const cdecl::Function& decl, const DllFunctionDef* def, std::string& why)
    {
        const TypeRef& t = decl.result;
        const cdecl::Type& x = *t;
        DllArg& r = f.result;
        r.cname = "résultat";
        r.outPin = "result";
        r.ctype = m_.spell(t, why);
        if (r.ctype.empty()) return false;
        const std::string wanted = def ? def->resultAs : std::string();
        if (isScalar(x.kind)) {
            const bool canBool = x.kind == Kind::Int || x.kind == Kind::Char;
            f.resultChoices = canBool ? std::vector<std::string>{"number", "bool"} : std::vector<std::string>{x.kind == Kind::Bool ? "bool" : "number"};
            const std::string as = choose(wanted, f.resultChoices, (canBool && boolNamed(x)) || x.kind == Kind::Bool ? "bool" : "number");
            r.way = DllWay::Value;
            r.elem = m_.scalarElem(x, as == "bool");
            r.pinType = m_.scalarPin(x, as == "bool");
            r.elemC = r.ctype;
            r.effective.as = as;
            f.checkChoices = as == "bool" ? std::vector<std::string>{"", "zero"} : std::vector<std::string>{"", "nonzero", "negative", "zero"};
            if (as == "number" && !x.isSigned && x.kind != Kind::Enum) f.checkChoices = {"", "nonzero", "zero"};
            f.hasResult = true;
            return true;
        }
        if (x.kind == Kind::Record) {
            std::string w;
            const std::string name = m_.recordType(x.index, w);
            if (name.empty()) {
                why = "la struct « " + m_.recordName(x.index) + " » ne se traduit pas" + (w.empty() ? "" : " : " + w);
                return false;
            }
            r.way = DllWay::Value;
            r.elem = DllElem::Cluster;
            r.pinType = name;
            r.elemC = r.ctype;
            f.resultChoices = {"value"};
            r.effective.as = "value";
            f.hasResult = true;
            return true;
        }
        if (x.kind == Kind::Pointer) {
            const cdecl::Type& to = *x.target;
            const bool text = to.kind == Kind::Char || to.kind == Kind::WChar;
            f.resultChoices = text ? std::vector<std::string>{"string", "address"} : std::vector<std::string>{"address"};
            const std::string as = choose(wanted, f.resultChoices, text ? "string" : "address");
            f.checkChoices = {"", "null"};
            f.hasResult = true;
            r.effective.as = as;
            if (as == "string") {
                r.way = DllWay::StringOut;
                r.wide = to.kind == Kind::WChar;
                r.ansi = !r.wide && lib_.def.encoding == "ansi";
                r.pinType = "string";
                r.elemC = r.wide ? "wchar_t" : "char";
                return true;
            }
            r.way = DllWay::Value;
            r.elem = DllElem::Address;
            r.pinType = "u64";
            r.elemC = r.ctype;
            return true;
        }
        why = "ce type de résultat n'est pas pris en charge";
        return false;
    }

public:
    std::vector<std::string> notes_;

private:
    DllLibrary& lib_;
    Mapper& m_;
};

// --- Le bloc d'une fonction ------------------------------------------------------------------------------------------------

Json pinJson(const std::string& id, const std::string& name, const std::string& type, bool optional, const DllLibrary* lib = nullptr)
{
    Json p = Json::object();
    p.set("id", id);
    p.set("name", name);
    p.set("type", type);
    if (lib) {
        std::string base = type;
        while (base.size() > 2 && base.compare(base.size() - 2, 2, "[]") == 0) base.erase(base.size() - 2);
        for (const auto& e : lib->enumTypes)
            if (e.second == base) p.set("enum", true);   // une énumération de la bibliothèque, pas un cluster
    }
    if (optional) {
        if (type == "bool") p.set("default", false);
        else if (type == "string") p.set("default", "");
        else if (type.size() > 2 && type.compare(type.size() - 2, 2, "[]") == 0) p.set("default", Json::array());
        else if (type[0] == 'i' || type[0] == 'u' || type[0] == 'f') p.set("default", 0);
        else p.set("default", nullptr);
    }
    return p;
}

Json functionBlock(const DllLibrary& lib, const DllFunction& f)
{
    const cdecl::Function& decl = lib.header.functions[f.declIndex];
    Json b = Json::object();
    b.set("id", "dll." + lib.def.name + "." + f.name);
    b.set("name", f.name);
    b.set("category", kDllCategory);
    b.set("group", lib.def.name);
    b.set("style", "block");
    b.set("keywords", lib.def.name + " dll bibliothèque fonction " + f.name);
    std::string description;
    if (!decl.comment.empty()) description = decl.comment + "\n\n";
    description += decl.text + "\n\nFonction de la bibliothèque « " + lib.def.name + " » (" + std::string(kDllDir) + "/" + lib.def.header + ").";
    if (f.check == "nonzero") description += " Un résultat non nul lève une erreur, qui en porte le code.";
    else if (f.check == "negative") description += " Un résultat négatif lève une erreur, qui en porte le code.";
    else if (f.check == "zero") description += " Un résultat nul lève une erreur, qui porte le code d'erreur du système.";
    else if (f.check == "null") description += " Une adresse nulle lève une erreur, qui porte le code d'erreur du système.";
    description += " DLL introuvable, ou sans cette fonction : erreur −14.";
    b.set("description", description);
    Json ins = Json::array(), outs = Json::array();
    std::vector<std::string> callIns, callOuts;
    if (f.hasResult) outs.push(pinJson("result", "résultat", f.result.pinType, false, &lib));
    for (const DllArg& a : f.args) {
        if (!a.inPin.empty()) {
            const bool optional = a.way == DllWay::PtrInOut || a.way == DllWay::ArrayInOut || a.way == DllWay::StringInOut;
            ins.push(pinJson(a.inPin, a.cname, a.pinType, optional, &lib));
            callIns.push_back("$" + a.inPin);
        }
        if (!a.outPin.empty()) {
            outs.push(pinJson(a.outPin, a.cname, a.pinType, false, &lib));
            callOuts.push_back("$" + a.outPin);
        }
    }
    b.set("inputs", ins);
    b.set("outputs", outs);
    std::vector<std::string> args = callIns;
    args.insert(args.end(), callOuts.begin(), callOuts.end());
    args.push_back("$ICI");   // et non « $HERE », que pourrait porter un paramètre du C ; « ICI » est réservé, plus haut
    const std::string call = lib.ident() + "::call_" + f.name + "(" + join(args, ", ") + ");";
    Json code = Json::array();
    code.push(f.hasResult ? "$result = " + call : call);
    b.set("code", code);
    Json inc = Json::array();
    inc.push("\"" + lib.generatedHeader() + "\"");
    b.set("includes", inc);
    return b;
}

Json manageBlock(const DllLibrary& lib, const std::string& what)
{
    Json b = Json::object();
    const std::string n = lib.def.name;
    b.set("id", "dlllib." + n + "." + what);
    b.set("category", kDllCategory);
    b.set("group", n);
    b.set("style", "block");
    Json ins = Json::array(), outs = Json::array(), code = Json::array();
    if (what == "load") {
        b.set("name", "Charger « " + n + " »");
        b.set("keywords", n + " dll charger bibliothèque loadlibrary dlopen chemin");
        b.set("description", "Charge la bibliothèque « " + n + " » sans attendre le premier appel de l'une de ses fonctions, et rend le chemin "
                             "de la DLL chargée. Un chemin donné en entrée remplace son fichier (pour ce programme, jusqu'à ce qu'elle soit "
                             "déchargée) ; vide, elle se cherche à côté du programme, puis dans les dossiers du système. Déjà chargée, rien ne "
                             "change. Introuvable, ou de la mauvaise architecture : erreur −14.");
        ins.push(pinJson("path", "chemin", "string", true));
        outs.push(pinJson("out", "chemin chargé", "string", false));
        code.push("$out = " + lib.ident() + "::library().load($path, $ICI);");
    } else if (what == "unload") {
        b.set("name", "Décharger « " + n + " »");
        b.set("keywords", n + " dll décharger libérer bibliothèque freelibrary dlclose");
        b.set("description", "Décharge la bibliothèque « " + n + " », et rend vrai si elle était chargée. L'appel suivant de l'une de ses "
                             "fonctions la recharge. À ne faire que quand plus rien ne s'en sert, ni une autre tâche, ni une adresse qu'elle a "
                             "rendue.");
        outs.push(pinJson("out", "déchargée ?", "bool", false));
        code.push("$out = " + lib.ident() + "::library().unload();");
    } else {
        b.set("name", "« " + n + " » chargée ?");
        b.set("keywords", n + " dll chargée bibliothèque présente");
        b.set("description", "Vrai si la bibliothèque « " + n + " » est chargée : par le bloc « Charger », ou par l'appel de l'une de ses fonctions.");
        outs.push(pinJson("out", "chargée ?", "bool", false));
        code.push("$out = " + lib.ident() + "::library().loaded();");
    }
    b.set("inputs", ins);
    b.set("outputs", outs);
    b.set("code", code);
    Json inc = Json::array();
    inc.push("\"" + lib.generatedHeader() + "\"");
    b.set("includes", inc);
    return b;
}

std::string platformFile(const DllLibraryDef& d)
{
#if defined(_WIN32)
    return d.fileWindows;
#elif defined(__APPLE__)
    return d.fileMac;
#else
    return d.fileLinux;
#endif
}

}  // namespace

// --- Définitions ---------------------------------------------------------------------------------------------------------

Json DllParamOptions::toJson() const
{
    Json j = Json::object();
    if (!dir.empty()) j.set("dir", dir);
    if (!as.empty()) j.set("as", as);
    if (!size.empty()) j.set("size", size);
    if (!autoValue.empty()) j.set("auto", autoValue);
    if (!encoding.empty()) j.set("encoding", encoding);
    return j;
}

DllParamOptions DllParamOptions::fromJson(const Json& j)
{
    DllParamOptions o;
    o.dir = j["dir"].asString();
    o.as = j["as"].asString();
    o.size = j["size"].isNumber() ? std::to_string(j["size"].asInt()) : j["size"].asString();
    o.autoValue = j["auto"].asString();
    o.encoding = j["encoding"].asString();
    return o;
}

Json DllFunctionDef::toJson() const
{
    Json j = Json::object();
    j.set("name", name);
    if (!check.empty()) j.set("check", check);
    if (!resultAs.empty()) j.set("result", resultAs);
    Json ps = Json::object();
    for (const auto& p : params)
        if (!p.second.empty()) ps.set(p.first, p.second.toJson());
    if (!ps.members().empty()) j.set("params", ps);
    return j;
}

Json DllLibraryDef::toJson() const
{
    Json j = Json::object();
    j.set("format", kDllFormat);
    if (!description.empty()) j.set("description", description);
    Json files = Json::object();
    files.set("windows", fileWindows);
    files.set("linux", fileLinux);
    if (!fileMac.empty()) files.set("macos", fileMac);
    j.set("file", files);
    j.set("header", header);
    j.set("convention", convention);
    j.set("encoding", encoding);
    j.set("copy", copy);
    if (!defines.empty()) {
        Json ds = Json::array();
        for (const std::string& d : defines) ds.push(d);
        j.set("defines", ds);
    }
    Json fs = Json::array();
    for (const DllFunctionDef& f : functions) fs.push(f.toJson());
    j.set("functions", fs);
    return j;
}

const DllFunctionDef* DllLibraryDef::function(const std::string& fname) const
{
    for (const DllFunctionDef& f : functions)
        if (f.name == fname) return &f;
    return nullptr;
}

bool isLibraryName(const std::string& name)
{
    if (name.empty() || name.size() > 40) return false;
    if (!((name[0] >= 'a' && name[0] <= 'z') || (name[0] >= 'A' && name[0] <= 'Z'))) return false;
    for (const char c : name)
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-')) return false;
    return true;
}

bool readLibraryDef(const Json& j, const std::string& name, DllLibraryDef& out, std::string& err)
{
    if (!j.isObject()) {
        err = "un objet JSON est attendu";
        return false;
    }
    if (j["format"].asInt(1) > kDllFormat) {
        err = "format plus récent que cette version de l'outil";
        return false;
    }
    out = DllLibraryDef();
    out.name = name;
    out.description = j["description"].asString();
    const Json& file = j["file"];
    if (file.isString()) {
        out.fileWindows = file.asString();
    } else {
        out.fileWindows = file["windows"].asString();
        out.fileLinux = file["linux"].asString();
        out.fileMac = file["macos"].asString();
    }
    out.header = j["header"].asString(name + ".h");
    out.convention = j["convention"].asString("c") == "stdcall" ? "stdcall" : "c";
    out.encoding = j["encoding"].asString("utf8") == "ansi" ? "ansi" : "utf8";
    out.copy = j["copy"].asBool(true);
    for (const Json& d : j["defines"].items())
        if (d.isString() && !trim(d.asString()).empty()) out.defines.push_back(trim(d.asString()));
    std::set<std::string> seen;
    for (const Json& fj : j["functions"].items()) {
        DllFunctionDef f;
        f.name = fj.isString() ? fj.asString() : fj["name"].asString();
        if (f.name.empty() || !seen.insert(f.name).second) continue;
        f.check = fj["check"].asString();
        f.resultAs = fj["result"].asString();
        for (const Json::Member& m : fj["params"].members()) f.params[m.first] = DllParamOptions::fromJson(m.second);
        out.functions.push_back(f);
    }
    return true;
}

// --- Une bibliothèque ------------------------------------------------------------------------------------------------------

std::string DllLibrary::ident() const { return "fldll_" + cppIdent(def.name, "dll"); }
std::string DllLibrary::generatedHeader() const { return "fl_dll_" + cppIdent(def.name, "dll") + ".h"; }

const DllFunction* DllLibrary::function(const std::string& fname) const
{
    for (const DllFunction& f : functions)
        if (f.name == fname) return &f;
    return nullptr;
}

std::shared_ptr<DllLibrary> buildLibrary(const DllLibraryDef& def, const std::string& headerText, bool headerFound, const fs::path& dllDir,
                                         const std::vector<std::string>& takenTypes, const std::string& bits)
{
    auto lib = std::make_shared<DllLibrary>();
    lib->def = def;
    lib->headerFound = headerFound;
    lib->headerText = headerText;
    const auto reader = [&dllDir](const std::string& include, std::string& text) {
        if (include.empty() || include.find("..") != std::string::npos || include[0] == '/' || include[0] == '\\' ||
            include.find(':') != std::string::npos)
            return false;
        std::error_code ec;
        const fs::path p = dllDir / toPath(include);
        return fs::is_regular_file(p, ec) && readFile(p, text);
    };
    lib->header = cdecl::parseHeader(headerText, def.defines, reader, bits == "32" ? 32 : 64);
    const std::set<std::string> taken(takenTypes.begin(), takenTypes.end());
    Mapper m(*lib, taken);
    FunctionMapper fm(*lib, m);
    std::set<std::string> listed;
    for (std::size_t i = 0; i < lib->header.functions.size(); ++i) {
        const cdecl::Function& decl = lib->header.functions[i];
        DllFunction f;
        f.declIndex = i;
        const DllFunctionDef* fdef = def.function(decl.name);
        f.enabled = fdef != nullptr;
        fm.notes_.clear();
        fm.map(f, decl, fdef);
        for (const std::string& n : fm.notes_) f.notes.push_back(n);
        listed.insert(decl.name);
        lib->functions.push_back(std::move(f));
    }
    for (const DllFunctionDef& fdef : def.functions) {
        if (listed.count(fdef.name)) continue;
        DllFunction f;
        f.name = fdef.name;
        f.enabled = true;
        f.declIndex = kNoDecl;
        f.why = headerFound ? "elle n'est plus dans l'en-tête" : "l'en-tête « " + def.header + " » est introuvable";
        lib->functions.push_back(std::move(f));
        lib->warnings.push_back(std::string(kDllDir) + "/" + def.name + ".json : la fonction « " + fdef.name + " » : " + lib->functions.back().why);
    }
    m.collectTypes();
    for (DllFunction& f : lib->functions)
        if (f.enabled && f.ok) f.block = functionBlock(*lib, f);
    // La DLL de ce système, si on la trouve : elle sera copiée à côté du programme.
    const std::string file = platformFile(def);
    if (!file.empty()) {
        std::error_code ec;
        const fs::path p = toPath(file);
        const fs::path candidate = p.is_absolute() ? p : dllDir / p;
        if (fs::is_regular_file(candidate, ec)) lib->dllFile = candidate;
    }
    if (!headerFound) lib->warnings.push_back(std::string(kDllDir) + "/" + def.name + ".json : l'en-tête « " + def.header + " » est introuvable");
    return lib;
}

std::vector<std::shared_ptr<DllLibrary>> loadLibraries(const fs::path& projectDir, const std::vector<std::string>& takenTypes,
                                                       const std::string& bits, std::vector<std::string>& warnings)
{
    std::vector<std::shared_ptr<DllLibrary>> out;
    const fs::path dir = projectDir / kDllDir;
    std::error_code ec;
    if (!fs::is_directory(dir, ec)) return out;
    std::vector<fs::path> files;
    for (const auto& entry : fs::directory_iterator(dir, ec)) {
        if (!entry.is_regular_file(ec)) continue;
        const std::string name = fromPath(entry.path().filename());
        if (endsWith(toLowerAscii(name), ".json")) files.push_back(entry.path());
    }
    std::sort(files.begin(), files.end());
    std::vector<std::string> taken = takenTypes;
    for (const fs::path& file : files) {
        const std::string fname = fromPath(file.filename());
        const std::string name = fname.substr(0, fname.size() - 5);
        const std::string origin = std::string(kDllDir) + "/" + fname;
        if (!isLibraryName(name)) {
            warnings.push_back(origin + " : « " + name + " » ne convient pas comme nom de bibliothèque (des lettres sans accent, des chiffres, « _ » ou « - »)");
            continue;
        }
        bool clash = false;   // deux bibliothèques au même nom dans le code C++ (« a-b » et « a_b ») : la seconde est écartée
        for (const auto& l : out) clash = clash || toLowerAscii(l->ident()) == toLowerAscii("fldll_" + cppIdent(name, "dll"));
        if (clash) {
            warnings.push_back(origin + " : « " + name + " » a le même nom qu'une autre bibliothèque dans le code C++ ; renommez l'une des deux");
            continue;
        }
        std::string text, err;
        DllLibraryDef def;
        if (!readFile(file, text)) {
            warnings.push_back(origin + " : lecture impossible");
            continue;
        }
        try {
            if (!readLibraryDef(Json::parse(text), name, def, err)) {
                warnings.push_back(origin + " : " + err);
                continue;
            }
        } catch (const JsonError& e) {
            warnings.push_back(origin + " : " + e.what());
            continue;
        }
        std::string header;
        const bool found = !def.header.empty() && readFile(dir / toPath(def.header), header);
        auto lib = buildLibrary(def, header, found, dir, taken, bits);
        for (const TypeDef& t : lib->types) taken.push_back(t.name);
        for (const std::string& w : lib->warnings) warnings.push_back(w);
        out.push_back(lib);
    }
    return out;
}

Json libraryBlocks(const DllLibrary& lib)
{
    Json doc = Json::object();
    doc.set("format", 1);
    doc.set("library", "dll:" + lib.def.name);
    doc.set("named", true);   // ses broches peuvent être des types du projet : les struct et les enum de l'en-tête
    Json cats = Json::array();
    cats.push(kDllCategory);
    doc.set("categories", cats);
    Json blocks = Json::array();
    for (const char* what : {"load", "unload", "loaded"}) blocks.push(manageBlock(lib, what));
    for (const DllFunction& f : lib.functions)
        if (f.enabled && f.ok) blocks.push(f.block);
    doc.set("blocks", blocks);
    return doc;
}

// --- Ce que l'éditeur en montre -----------------------------------------------------------------------------------------

namespace {

Json strings(const std::vector<std::string>& v)
{
    Json a = Json::array();
    for (const std::string& s : v) a.push(s);
    return a;
}

Json argJson(const DllArg& a, const cdecl::Header& h, const cdecl::Param* p)
{
    Json j = Json::object();
    j.set("name", a.cname);
    if (p) j.set("ctype", cdecl::typeText(p->type, h));
    if (p && !p->sal.empty()) j.set("sal", p->sal + (p->salArg.empty() ? "" : "(" + p->salArg + ")"));
    j.set("way", wayName(a.way));
    j.set("elem", elemName(a.elem));
    if (!a.inPin.empty()) j.set("in", a.inPin);
    if (!a.outPin.empty()) j.set("out", a.outPin);
    if (a.way != DllWay::Auto) j.set("type", a.pinType);
    j.set("options", a.effective.toJson());
    if (!a.asChoices.empty()) j.set("asChoices", strings(a.asChoices));
    if (!a.dirChoices.empty()) j.set("dirChoices", strings(a.dirChoices));
    if (a.sized) j.set("sized", true);
    if (a.canAuto) j.set("canAuto", true);
    if (a.encoded) j.set("encoded", true);
    return j;
}

}  // namespace

Json libraryJson(const DllLibrary& lib, bool full)
{
    Json j = Json::object();
    j.set("name", lib.def.name);
    int enabled = 0, broken = 0;
    for (const DllFunction& f : lib.functions) {
        if (!f.enabled) continue;
        ++enabled;
        if (!f.ok) ++broken;
    }
    j.set("enabled", enabled);
    j.set("broken", broken);
    j.set("headerFound", lib.headerFound);
    int errors = 0;
    for (const cdecl::Diagnostic& d : lib.header.diagnostics) errors += d.error ? 1 : 0;
    j.set("errors", errors);
    j.set("dllFound", !lib.dllFile.empty());
    Json blocks = Json::array();   // les fonctions qui sont des blocs, pour l'arbre du projet
    for (const DllFunction& f : lib.functions)
        if (f.enabled && f.ok) blocks.push(f.name);
    j.set("blocks", blocks);
    if (!full) return j;
    j.set("definition", lib.def.toJson());
    j.set("header", lib.headerText);
    j.set("dllFile", lib.dllFile.empty() ? std::string() : nativePath(lib.dllFile));
    Json fns = Json::array();
    for (const DllFunction& f : lib.functions) {
        Json fj = Json::object();
        fj.set("name", f.name);
        fj.set("enabled", f.enabled);
        fj.set("ok", f.ok);
        if (!f.why.empty()) fj.set("why", f.why);
        if (!f.notes.empty()) fj.set("notes", strings(f.notes));
        const cdecl::Function* decl = f.declIndex == kNoDecl ? nullptr : &lib.header.functions[f.declIndex];
        if (decl) {
            fj.set("line", decl->line);
            if (!decl->file.empty()) fj.set("file", decl->file);
            fj.set("text", decl->text);
            if (!decl->comment.empty()) fj.set("comment", decl->comment);
            fj.set("ctype", cdecl::typeText(decl->result, lib.header));
        }
        fj.set("call", f.call);
        if (f.ok) {
            fj.set("check", f.check);
            fj.set("checkChoices", strings(f.checkChoices));
            if (f.hasResult) {
                Json r = Json::object();
                r.set("type", f.result.pinType);
                r.set("as", f.result.effective.as);
                r.set("choices", strings(f.resultChoices));
                fj.set("result", r);
            }
            Json ps = Json::array();
            for (std::size_t i = 0; i < f.args.size(); ++i)
                ps.push(argJson(f.args[i], lib.header, decl && i < decl->params.size() ? &decl->params[i] : nullptr));
            fj.set("params", ps);
        }
        fns.push(fj);
    }
    j.set("functions", fns);
    Json types = Json::array();
    for (const TypeDef& t : lib.types) types.push(t.toJson());
    j.set("types", types);
    Json diags = Json::array();
    for (const cdecl::Diagnostic& d : lib.header.diagnostics) {
        Json dj = Json::object();
        dj.set("line", d.line);
        if (!d.file.empty()) dj.set("file", d.file);
        dj.set("message", d.message);
        dj.set("error", d.error);
        diags.push(dj);
    }
    j.set("diagnostics", diags);
    j.set("warnings", strings(lib.warnings));
    j.set("constants", static_cast<int>(lib.header.constants.size()));
    return j;
}

// --- fl_dll_<nom>.h ------------------------------------------------------------------------------------------------------

namespace {

class HeaderWriter {
public:
    HeaderWriter(const DllLibrary& lib, const ProjectAnalysis& analysis) : lib_(lib), an_(analysis) {}

    bool write(std::string& out, std::string& err)
    {
        std::string h;
        const std::string n = lib_.def.name;
        h += "// " + lib_.generatedHeader() + " — la bibliothèque « " + n + " » (" + kDllDir + "/" + n + ".json, " + kDllDir + "/" + lib_.def.header + ").\n";
        h += "// Ce que ses blocs appellent : chaque fonction convertit ses entrées vers les types du C, appelle la fonction de la\n";
        h += "// DLL par son adresse, trouvée au premier appel, puis rend ses sorties. Généré par Filaire : l'outil le réécrit.\n";
        h += "#pragma once\n\n#include <algorithm>\n#include <cstddef>\n#include <cstdint>\n#include <string>\n#include <vector>\n\n";
        h += "#include \"fl_runtime.h\"\n#include \"fl_dll.h\"\n";
        if (!lib_.types.empty()) h += "#include \"fl_types.h\"\n";   // ses clusters et ses énumérations
        h += "\nnamespace " + lib_.ident() + " {\n";
        // Les struct, telles que la DLL les voit.
        for (const int index : lib_.recordOrder) {
            const cdecl::Record& r = lib_.header.records[static_cast<std::size_t>(index)];
            const std::string cident = lib_.recordIdents.at(index);
            h += "\n// struct « " + (r.name.empty() ? r.tag : r.name) + " »" + (r.pack ? ", alignée sur " + std::to_string(r.pack) + " octet" + (r.pack > 1 ? "s" : "") : std::string()) + "\n";
            if (r.pack) h += "#pragma pack(push, " + std::to_string(r.pack) + ")\n";
            h += "struct " + cident + " {\n";
            for (const cdecl::Field& f : r.fields) h += "    " + fieldDecl(f) + ";\n";
            h += "};\n";
            if (r.pack) h += "#pragma pack(pop)\n";
            if (!conversions(index, h, err)) return false;
        }
        h += "\n// La bibliothèque : son nom, et son fichier sur ce système.\n";
        h += "inline flrt::dll::Library& library()\n{\n";
        h += "    static flrt::dll::Library lib(" + cppStringLiteral(n) + ", FLRT_DLL_FILE(" + cppStringLiteral(lib_.def.fileWindows) + ", " +
             cppStringLiteral(lib_.def.fileLinux) + ", " + cppStringLiteral(lib_.def.fileMac) + "));\n";
        h += "    return lib;\n}\n";
        for (const DllFunction& f : lib_.functions) {
            if (!f.enabled || !f.ok) continue;
            if (!function(f, h, err)) return false;
        }
        h += "\n}  // namespace " + lib_.ident() + "\n";
        out = h;
        return true;
    }

private:
    // Le nom C++ d'un champ de struct C : le sien, sauf s'il est un mot du C++.
    static std::string cfield(const std::string& name) { return isCppReserved(name) ? name + "_" : name; }

    std::string spell(const TypeRef& t) const
    {
        const cdecl::Type& x = *t;
        switch (x.kind) {
            case Kind::Record: {
                const auto it = lib_.recordIdents.find(x.index);
                return it == lib_.recordIdents.end() ? std::string("void") : it->second;
            }
            case Kind::Pointer: {
                const cdecl::Type& to = *x.target;
                if (to.kind == Kind::Function || to.kind == Kind::Unknown) return "void*";
                if (to.kind == Kind::Record && !lib_.recordIdents.count(to.index)) return to.isConst ? "const void*" : "void*";
                const std::string inner = spell(x.target);
                if (to.kind == Kind::Pointer) return inner + (to.isConst ? " const*" : "*");
                return (to.isConst ? "const " : "") + inner + "*";
            }
            default: return x.spelling;
        }
    }

    std::string fieldDecl(const cdecl::Field& f) const
    {
        const cdecl::Type& x = *f.type;
        if (x.kind == Kind::Array) return spell(x.target) + " " + cfield(f.name) + "[" + std::to_string(x.count) + "]";
        return spell(f.type) + " " + cfield(f.name);
    }

    const TypeInfo* info(const std::string& filaireName, std::string& err) const
    {
        const TypeInfo* t = an_.findType(filaireName);
        if (!t) err = "le type « " + filaireName + " » de la bibliothèque « " + lib_.def.name + " » manque à l'analyse";
        return t;
    }

    // Une valeur simple d'un champ : de Filaire vers le C (toC), ou l'inverse.
    std::string scalarIn(const cdecl::Type& t, const std::string& v, const std::string& ctype) const
    {
        if (t.kind == Kind::Pointer) return "flrt::dll::pointer<" + ctype + ">(" + v + ")";
        if (t.kind == Kind::Enum && lib_.enumTypes.count(t.index)) return "static_cast<" + ctype + ">(static_cast<int32_t>(" + v + "))";
        if (t.kind == Kind::Bool || (t.kind == Kind::Int && boolNamed(t))) return "static_cast<" + ctype + ">(" + v + " ? 1 : 0)";
        return "static_cast<" + ctype + ">(" + v + ")";
    }

    std::string scalarOut(const cdecl::Type& t, const std::string& c, const std::string& pinType) const
    {
        if (t.kind == Kind::Pointer) return "flrt::dll::address(" + c + ")";
        if (t.kind == Kind::Enum && lib_.enumTypes.count(t.index))
            return "static_cast<" + cppType(parseType(pinType)) + ">(static_cast<int32_t>(" + c + "))";
        if (t.kind == Kind::Bool || (t.kind == Kind::Int && boolNamed(t))) return "(" + c + " != 0)";
        return "static_cast<" + cppType(parseType(pinType)) + ">(" + c + ")";
    }

    bool conversions(int index, std::string& h, std::string& err)
    {
        const cdecl::Record& r = lib_.header.records[static_cast<std::size_t>(index)];
        const std::string name = lib_.recordTypes.at(index);
        const TypeInfo* ti = info(name, err);
        if (!ti) return false;
        const std::string cident = lib_.recordIdents.at(index);
        const std::string flt = "flt::" + ti->ident;
        std::string toC = "inline void to_c(const " + flt + "& v, " + cident + "& c)\n{\n";
        std::string fromC = "inline void from_c(const " + cident + "& c, " + flt + "& v)\n{\n";
        bool anyArray = false;
        for (std::size_t k = 0; k < r.fields.size() && k < ti->fields.size(); ++k) {
            const cdecl::Field& f = r.fields[k];
            const FieldInfo& fi = ti->fields[k];
            const std::string cf = "c." + cfield(f.name);
            const std::string vf = "v." + fi.ident;
            const cdecl::Type& x = *f.type;
            const std::string pin = typeId(fi.type);
            if (x.kind == Kind::Array) {
                anyArray = true;
                const cdecl::Type& e = *x.target;
                const std::string count = std::to_string(x.count);
                if (e.kind == Kind::Char) {
                    toC += "    flrt::dll::put_string(" + vf + ", " + cf + ", " + count + ", " + encodingArg(false) + ");\n";
                    fromC += "    " + vf + " = flrt::dll::get_string(" + cf + ", " + count + ", " + encodingArg(false) + ");\n";
                } else if (e.kind == Kind::WChar) {
                    toC += "    flrt::dll::put_wstring(" + vf + ", " + cf + ", " + count + ");\n";
                    fromC += "    " + vf + " = flrt::dll::get_wstring(" + cf + ", " + count + ");\n";
                } else if (e.kind == Kind::Record) {
                    toC += "    for (std::size_t i = 0; i < " + count + "; ++i) {\n        if (i < " + vf + ".size()) to_c(" + vf + "[i], " + cf + "[i]);\n        else " + cf + "[i] = " + spell(x.target) + "{};\n    }\n";
                    fromC += "    " + vf + ".resize(" + count + ");\n    for (std::size_t i = 0; i < " + count + "; ++i) from_c(" + cf + "[i], " + vf + "[i]);\n";
                } else {
                    const std::string elemPin = pin.size() > 2 ? pin.substr(0, pin.size() - 2) : pin;
                    const std::string ce = spell(x.target);
                    const std::string zero = !ce.empty() && ce.back() == '*' ? std::string("nullptr") : "static_cast<" + ce + ">(0)";
                    toC += "    for (std::size_t i = 0; i < " + count + "; ++i) " + cf + "[i] = i < " + vf + ".size() ? " + scalarIn(e, vf + "[i]", ce) + " : " + zero + ";\n";
                    fromC += "    " + vf + ".resize(" + count + ");\n    for (std::size_t i = 0; i < " + count + "; ++i) " + vf + "[i] = " + scalarOut(e, cf + "[i]", elemPin) + ";\n";
                }
            } else if (x.kind == Kind::Record) {
                toC += "    to_c(" + vf + ", " + cf + ");\n";
                fromC += "    from_c(" + cf + ", " + vf + ");\n";
            } else {
                toC += "    " + cf + " = " + scalarIn(x, vf, spell(f.type)) + ";\n";
                fromC += "    " + vf + " = " + scalarOut(x, cf, pin) + ";\n";
            }
        }
        (void)anyArray;
        h += toC + "}\n" + fromC + "}\n";
        return true;
    }

    std::string encodingArg(bool ansi) const { return ansi ? "true" : (lib_.def.encoding == "ansi" ? "true" : "false"); }

    // Conversions d'un élément, selon sa sorte.
    std::string elemIn(const DllArg& a, const std::string& v) const
    {
        switch (a.elem) {
            case DllElem::Bool: return "static_cast<" + a.elemC + ">(" + v + " ? 1 : 0)";
            case DllElem::Enum: return "static_cast<" + a.elemC + ">(static_cast<int32_t>(" + v + "))";
            case DllElem::Address: return "flrt::dll::pointer<" + a.elemC + ">(" + v + ")";
            default: return "static_cast<" + a.elemC + ">(" + v + ")";
        }
    }

    std::string elemOut(const DllArg& a, const std::string& c) const
    {
        std::string pin = a.pinType;
        while (pin.size() > 2 && pin.compare(pin.size() - 2, 2, "[]") == 0) pin.erase(pin.size() - 2);
        switch (a.elem) {
            case DllElem::Bool: return "(" + c + " != 0)";
            case DllElem::Enum: return "static_cast<" + cppType(parseType(pin)) + ">(static_cast<int32_t>(" + c + "))";
            case DllElem::Address: return "flrt::dll::address(" + c + ")";
            default: return "static_cast<" + cppType(parseType(pin)) + ">(" + c + ")";
        }
    }

    // L'expression d'une taille de tampon.
    std::string sizeExpr(const DllArg& a, const std::vector<DllArg>& args) const
    {
        if (startsWith(a.size, "len:")) return lengthOf(a.size.substr(4), args);
        if (!a.size.empty() && !(a.size[0] >= '0' && a.size[0] <= '9'))
            return "flrt::dll::count(in_" + a.size + ", " + cppStringLiteral(a.size) + ", where)";
        return "static_cast<std::size_t>(" + (a.size.empty() ? std::string("256") : a.size) + ")";
    }

    std::string lengthOf(const std::string& cname, const std::vector<DllArg>& args) const
    {
        for (const DllArg& b : args) {
            if (b.cname != cname) continue;
            if (b.way == DllWay::StringIn || b.way == DllWay::StringInOut) return (b.wide ? "w_" : "s_") + cname + ".size()";
            return "in_" + cname + ".size()";
        }
        return "static_cast<std::size_t>(0)";
    }

    bool function(const DllFunction& f, std::string& h, std::string& err)
    {
        (void)err;
        const cdecl::Function& decl = lib_.header.functions[f.declIndex];
        std::vector<std::string> params, ctypes, callArgs, pre, post, autos;
        for (const DllArg& a : f.args) {
            if (!a.inPin.empty()) params.push_back("const " + cppType(parseType(a.pinType)) + "& in_" + a.cname);
        }
        for (const DllArg& a : f.args) {
            if (!a.outPin.empty()) params.push_back(cppType(parseType(a.pinType)) + "& out_" + a.cname);
        }
        params.push_back("const char* where");
        for (const DllArg& a : f.args) {
            ctypes.push_back(a.ctype);
            const std::string in = "in_" + a.cname, out = "out_" + a.cname, c = "c_" + a.cname;
            switch (a.way) {
                case DllWay::Value:
                    if (a.elem == DllElem::Cluster) {
                        pre.push_back(a.elemC + " " + c + "{};");
                        pre.push_back("to_c(" + in + ", " + c + ");");
                        callArgs.push_back(c);
                    } else {
                        callArgs.push_back(elemIn(a, in));
                    }
                    break;
                case DllWay::Auto: {
                    const std::string kind = a.autoValue.substr(0, a.autoValue.find(':'));
                    const std::string ref = a.autoValue.substr(a.autoValue.find(':') + 1);
                    const std::string v = kind == "size" ? "n_" + ref : lengthOf(ref, f.args);
                    autos.push_back("const " + a.ctype + " " + c + " = static_cast<" + a.ctype + ">(" + v + ");");
                    callArgs.push_back(c);
                    break;
                }
                case DllWay::PtrIn:
                case DllWay::PtrInOut:
                case DllWay::PtrOut:
                    if (a.elem == DllElem::Cluster) {
                        pre.push_back(a.elemC + " " + c + "{};");
                        if (a.way != DllWay::PtrOut) pre.push_back("to_c(" + in + ", " + c + ");");
                        if (a.way != DllWay::PtrIn) post.push_back("from_c(" + c + ", " + out + ");");
                    } else {
                        pre.push_back(a.elemC + " " + c + (a.way == DllWay::PtrOut ? "{}" : " = " + elemIn(a, in)) + ";");
                        if (a.way != DllWay::PtrIn) post.push_back(out + " = " + elemOut(a, c) + ";");
                    }
                    callArgs.push_back("&" + c);
                    break;
                case DllWay::ArrayIn:
                    pre.push_back("std::vector<" + a.elemC + "> " + c + "(" + in + ".size());");
                    if (a.elem == DllElem::Cluster)
                        pre.push_back("for (std::size_t i = 0; i < " + in + ".size(); ++i) to_c(" + in + "[i], " + c + "[i]);");
                    else
                        pre.push_back("for (std::size_t i = 0; i < " + in + ".size(); ++i) " + c + "[i] = " + elemIn(a, in + "[i]") + ";");
                    callArgs.push_back(c + ".data()");
                    break;
                case DllWay::ArrayOut:
                case DllWay::ArrayInOut:
                    pre.push_back("const std::size_t n_" + a.cname + " = " + sizeExpr(a, f.args) + ";");
                    pre.push_back("std::vector<" + a.elemC + "> " + c + "(n_" + a.cname + " ? n_" + a.cname + " : 1);");
                    if (a.way == DllWay::ArrayInOut) {
                        if (a.elem == DllElem::Cluster)
                            pre.push_back("for (std::size_t i = 0; i < " + in + ".size() && i < n_" + a.cname + "; ++i) to_c(" + in + "[i], " + c + "[i]);");
                        else
                            pre.push_back("for (std::size_t i = 0; i < " + in + ".size() && i < n_" + a.cname + "; ++i) " + c + "[i] = " + elemIn(a, in + "[i]") + ";");
                    }
                    post.push_back(out + ".resize(n_" + a.cname + ");");
                    if (a.elem == DllElem::Cluster)
                        post.push_back("for (std::size_t i = 0; i < n_" + a.cname + "; ++i) from_c(" + c + "[i], " + out + "[i]);");
                    else
                        post.push_back("for (std::size_t i = 0; i < n_" + a.cname + "; ++i) " + out + "[i] = " + elemOut(a, c + "[i]") + ";");
                    callArgs.push_back(c + ".data()");
                    break;
                case DllWay::StringIn:
                    if (a.wide) {
                        pre.push_back("std::wstring w_" + a.cname + " = flrt::dll::widen(" + in + ");");
                        if (a.constTarget) callArgs.push_back("w_" + a.cname + ".c_str()");
                        else {
                            pre.push_back("std::vector<wchar_t> " + c + "(w_" + a.cname + ".begin(), w_" + a.cname + ".end());");
                            pre.push_back(c + ".push_back(L'\\0');");
                            callArgs.push_back(c + ".data()");
                        }
                    } else {
                        pre.push_back("std::string s_" + a.cname + " = flrt::dll::encode(" + in + ", " + (a.ansi ? "true" : "false") + ");");
                        if (a.constTarget) callArgs.push_back("s_" + a.cname + ".c_str()");
                        else {
                            pre.push_back("std::vector<char> " + c + "(s_" + a.cname + ".begin(), s_" + a.cname + ".end());");
                            pre.push_back(c + ".push_back('\\0');");
                            callArgs.push_back(c + ".data()");
                        }
                    }
                    break;
                case DllWay::StringOut:
                case DllWay::StringInOut: {
                    const std::string ch = a.wide ? "wchar_t" : "char";
                    if (a.way == DllWay::StringInOut) {
                        if (a.wide) pre.push_back("std::wstring w_" + a.cname + " = flrt::dll::widen(" + in + ");");
                        else pre.push_back("std::string s_" + a.cname + " = flrt::dll::encode(" + in + ", " + (a.ansi ? "true" : "false") + ");");
                    }
                    pre.push_back("const std::size_t n_" + a.cname + " = " + sizeExpr(a, f.args) + ";");
                    pre.push_back("std::vector<" + ch + "> " + c + "(n_" + a.cname + " + 1, " + ch + "(0));");
                    if (a.way == DllWay::StringInOut) {
                        const std::string src = (a.wide ? "w_" : "s_") + a.cname;
                        pre.push_back("std::copy_n(" + src + ".begin(), (std::min)(" + src + ".size(), n_" + a.cname + "), " + c + ".begin());");
                    }
                    if (a.wide) post.push_back(out + " = flrt::dll::narrow(" + c + ".data(), n_" + a.cname + ");");
                    else post.push_back(out + " = flrt::dll::decode(" + c + ".data(), n_" + a.cname + ", " + (a.ansi ? "true" : "false") + ");");
                    callArgs.push_back(c + ".data()");
                    break;
                }
            }
        }
        const std::string callMacro = f.call == "stdcall" ? "FLRT_DLL_STDCALL" : f.call == "fastcall" ? "FLRT_DLL_FASTCALL" : f.call == "cdecl" ? "FLRT_DLL_CDECL" : "";
        const std::string retC = f.hasResult ? f.result.ctype : "void";
        const std::string retPin = f.hasResult ? cppType(parseType(f.result.pinType)) : "void";
        h += "\n// " + decl.text + "\n";
        h += "inline " + retPin + " call_" + f.name + "(" + join(params, ", ") + ")\n{\n";
        h += "    using fn_t = " + retC + " (" + (callMacro.empty() ? std::string() : callMacro + " ") + "*)(" + join(ctypes, ", ") + ");\n";
        h += "    static flrt::dll::Function<fn_t> fn(library(), " + cppStringLiteral(f.name) + ", " +
             (ctypes.empty() ? std::string("0") : "flrt::dll::stack_bytes<" + join(ctypes, ", ") + ">()") + ", " + (f.call == "stdcall" ? "true" : "false") + ");\n";
        for (const std::string& line : pre) h += "    " + line + "\n";
        for (const std::string& line : autos) h += "    " + line + "\n";
        const std::string invoke = "fn.get(where)(" + join(callArgs, ", ") + ")";
        const bool system = f.check == "zero" || f.check == "null";
        if (f.hasResult) h += "    const auto r = " + invoke + ";\n";
        else h += "    " + invoke + ";\n";
        if (system) h += "    const int error = flrt::dll::last_error();\n";
        if (f.check == "nonzero") h += "    if (r != 0) flrt::dll::failed(library(), " + cppStringLiteral(f.name) + ", static_cast<long long>(r), where);\n";
        else if (f.check == "negative") h += "    if (r < 0) flrt::dll::failed(library(), " + cppStringLiteral(f.name) + ", static_cast<long long>(r), where);\n";
        else if (f.check == "zero") h += "    if (r == 0) flrt::dll::failed_system(library(), " + cppStringLiteral(f.name) + ", error, where);\n";
        else if (f.check == "null") h += "    if (r == nullptr) flrt::dll::failed_system(library(), " + cppStringLiteral(f.name) + ", error, where);\n";
        for (const std::string& line : post) h += "    " + line + "\n";
        if (f.hasResult) {
            const DllArg& r = f.result;
            if (r.way == DllWay::StringOut) {
                h += r.wide ? "    return flrt::dll::narrow(r);\n" : "    return flrt::dll::decode(r, " + std::string(r.ansi ? "true" : "false") + ");\n";
            } else if (r.elem == DllElem::Cluster) {
                h += "    " + retPin + " v{};\n    from_c(r, v);\n    return v;\n";
            } else {
                h += "    return " + elemOut(r, "r") + ";\n";
            }
        }
        h += "}\n";
        return true;
    }

    const DllLibrary& lib_;
    const ProjectAnalysis& an_;
};

}  // namespace

bool generateLibraryHeader(const DllLibrary& lib, const ProjectAnalysis& analysis, std::string& out, std::string& err)
{
    HeaderWriter w(lib, analysis);
    return w.write(out, err);
}

}  // namespace fl
