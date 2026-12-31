// banc_cdecl.cpp — le lecteur d'en-têtes C de la 0.49 (src/cdecl.cpp), seul : il lit un en-tête et dit en JSON ce
// qu'il y trouve. tests/test_dll_entete.py le compile avec src/cdecl.cpp et src/json.cpp.
//
//     banc_cdecl entete.h [-m32] [DEFINE…]
//
// -m32 : pour un programme 32 bits.
// Les en-têtes inclus par « #include "x.h" » se lisent dans le dossier du premier.
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "../src/cdecl.h"
#include "../src/json.h"

using namespace fl;
using namespace fl::cdecl;

static bool slurp(const std::string& path, std::string& out)
{
    std::ifstream in(path, std::ios::binary);
    if (!in) return false;
    std::ostringstream ss;
    ss << in.rdbuf();
    out = ss.str();
    return true;
}

static const char* callName(Call c)
{
    switch (c) {
        case Call::Cdecl: return "cdecl";
        case Call::Stdcall: return "stdcall";
        case Call::Fastcall: return "fastcall";
        case Call::Vectorcall: return "vectorcall";
        case Call::Thiscall: return "thiscall";
        default: return "";
    }
}

static const char* kindName(Kind k)
{
    switch (k) {
        case Kind::Void: return "void";
        case Kind::Bool: return "bool";
        case Kind::Int: return "int";
        case Kind::Float: return "float";
        case Kind::Char: return "char";
        case Kind::WChar: return "wchar";
        case Kind::Enum: return "enum";
        case Kind::Record: return "record";
        case Kind::Pointer: return "pointer";
        case Kind::Array: return "array";
        case Kind::Function: return "function";
        default: return "unknown";
    }
}

static Json typeJson(const TypeRef& t, const Header& h)
{
    Json j = Json::object();
    j.set("text", typeText(t, h));
    j.set("kind", kindName(t->kind));
    if (t->bytes) j.set("bytes", t->bytes);
    if (t->kind == Kind::Int) j.set("signed", t->isSigned);
    if (!t->spelling.empty()) j.set("spelling", t->spelling);
    if (t->isConst) j.set("const", true);
    if (!t->names.empty()) {
        Json n = Json::array();
        for (const std::string& s : t->names) n.push(s);
        j.set("names", n);
    }
    if (t->pointerSized) j.set("pointerSized", true);
    if (t->target) j.set("target", typeJson(t->target, h));
    if (t->kind == Kind::Array) j.set("count", static_cast<long long>(t->count));
    if (t->kind == Kind::Unknown) j.set("unknown", t->unknown);
    if (t->kind == Kind::Function) {
        j.set("call", callName(t->call));
        j.set("variadic", t->variadic);
        j.set("params", static_cast<int>(t->params.size()));
    }
    return j;
}

int main(int argc, char** argv)
{
    if (argc < 2) {
        std::fprintf(stderr, "usage : banc_cdecl entete.h [-m32] [DEFINE…]\n");
        return 2;
    }
    const std::string path = argv[1];
    std::string text;
    if (!slurp(path, text)) {
        std::fprintf(stderr, "lecture impossible : %s\n", path.c_str());
        return 2;
    }
    const bool narrow = argc > 2 && std::string(argv[2]) == "-m32";
    std::vector<std::string> defines;
    for (int i = narrow ? 3 : 2; i < argc; ++i) defines.push_back(argv[i]);
    const std::size_t slash = path.find_last_of('/');
    const std::string dir = slash == std::string::npos ? std::string(".") : path.substr(0, slash);
    const Header h = parseHeader(text, defines, [&](const std::string& name, std::string& out) { return slurp(dir + "/" + name, out); }, narrow ? 32 : 64);

    Json root = Json::object();
    Json fns = Json::array();
    for (const Function& f : h.functions) {
        Json j = Json::object();
        j.set("name", f.name);
        j.set("result", typeJson(f.result, h));
        j.set("call", callName(f.call));
        j.set("variadic", f.variadic);
        j.set("line", f.line);
        if (!f.file.empty()) j.set("file", f.file);
        j.set("comment", f.comment);
        j.set("text", f.text);
        Json ps = Json::array();
        for (const Param& p : f.params) {
            Json pj = Json::object();
            pj.set("name", p.name);
            pj.set("type", typeJson(p.type, h));
            if (!p.sal.empty()) pj.set("sal", p.sal);
            if (!p.salArg.empty()) pj.set("salArg", p.salArg);
            if (p.fromArray) pj.set("fromArray", true);
            ps.push(pj);
        }
        j.set("params", ps);
        fns.push(j);
    }
    root.set("functions", fns);
    Json recs = Json::array();
    for (const Record& r : h.records) {
        Json j = Json::object();
        j.set("tag", r.tag);
        j.set("name", r.name);
        j.set("union", r.isUnion);
        j.set("complete", r.complete);
        j.set("pack", r.pack);
        j.set("comment", r.comment);
        Json fs = Json::array();
        for (const Field& f : r.fields) {
            Json fj = Json::object();
            fj.set("name", f.name);
            fj.set("type", typeJson(f.type, h));
            fj.set("decl", typeText(f.type, h, f.name));
            if (f.bits >= 0) fj.set("bits", f.bits);
            fs.push(fj);
        }
        j.set("fields", fs);
        recs.push(j);
    }
    root.set("records", recs);
    Json ens = Json::array();
    for (const EnumDef& e : h.enums) {
        Json j = Json::object();
        j.set("tag", e.tag);
        j.set("name", e.name);
        j.set("complete", e.complete);
        Json vs = Json::array();
        for (const Enumerator& v : e.values) {
            Json vj = Json::array();
            vj.push(v.name);
            vj.push(static_cast<long long>(v.value));
            vs.push(vj);
        }
        j.set("values", vs);
        ens.push(j);
    }
    root.set("enums", ens);
    Json cs = Json::object();
    for (const Constant& c : h.constants) {
        if (c.of == Constant::Of::String) cs.set(c.name, c.s);
        else if (c.of == Constant::Of::Float) cs.set(c.name, c.f);
        else cs.set(c.name, static_cast<long long>(c.i));
    }
    root.set("constants", cs);
    Json ds = Json::array();
    for (const Diagnostic& d : h.diagnostics) {
        Json j = Json::object();
        j.set("line", d.line);
        if (!d.file.empty()) j.set("file", d.file);
        j.set("message", d.message);
        j.set("error", d.error);
        ds.push(j);
    }
    root.set("diagnostics", ds);
    Json td = Json::object();
    for (const auto& e : h.typedefs) td.set(e.first, typeText(e.second, h) + " = " + std::string(kindName(e.second->kind)));
    root.set("typedefs", td);
    std::printf("%s\n", root.dump(1).c_str());
    return 0;
}
