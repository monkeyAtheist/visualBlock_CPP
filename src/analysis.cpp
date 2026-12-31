#include "analysis.h"

#include "dll.h"
#include "formats.h"
#include "library.h"
#include "macros.h"
#include "textproject.h"
#include "view.h"

#include <algorithm>
#include <set>
#include <tuple>

namespace fl {

Json Diagnostic::toJson() const
{
    Json j = Json::object();
    j.set("severity", severity);
    j.set("vi", vi);
    j.set("node", node);
    j.set("pin", pin);
    j.set("wire", wire);
    j.set("message", message);
    if (line > 0) j.set("line", line);
    if (column > 0) j.set("column", column);
    if (compiler) j.set("compiler", true);
    if (macro >= 0) j.set("macro", macro);
    if (!file.empty()) j.set("file", file);
    if (!element.empty()) j.set("element", element);
    return j;
}

const FieldInfo* TypeInfo::field(const std::string& fieldId) const
{
    for (const FieldInfo& f : fields)
        if (f.id == fieldId) return &f;
    return nullptr;
}

const ValueInfo* TypeInfo::value(const std::string& valueId) const
{
    for (const ValueInfo& v : values)
        if (v.id == valueId) return &v;
    return nullptr;
}

const TypeInfo* ProjectAnalysis::findType(const std::string& name) const
{
    for (const TypeInfo& t : types)
        if (t.name == name) return &t;
    return nullptr;
}

const TypeInfo* ProjectAnalysis::findType(Type t) const
{
    return isNamed(t) ? findType(typeTagName(t.tag)) : nullptr;
}

std::vector<const FieldInfo*> ProjectAnalysis::fieldPath(const TypeInfo& t, const std::string& path, std::string* why) const
{
    std::vector<const FieldInfo*> chain;
    const TypeInfo* at = &t;
    std::string names;   // le chemin par les noms des champs traversés, pour les messages
    std::size_t start = 0;
    const auto fail = [&](const std::string& message) {
        if (why) *why = message;
        return std::vector<const FieldInfo*>{};
    };
    while (true) {
        const std::size_t dot = path.find('.', start);
        const std::string id = path.substr(start, dot == std::string::npos ? std::string::npos : dot - start);
        // Sur un objet (0.44), le premier pas peut être un attribut hérité : « t1/f2 ».
        const FieldInfo* f = chain.empty() && at->isClass ? classField(*at, id) : at->field(id);
        if (!f) {
            const std::string where = chain.empty() ? "" : ", dans « " + names + "." + path.substr(start) + " »";
            return fail("Ce nœud montre un champ que le type « " + at->name + " » n'a pas, ou n'a plus (« " + id + " »" + where + ") : retirez-le du nœud.");
        }
        chain.push_back(f);
        names += (names.empty() ? "" : ".") + f->name;
        if (dot == std::string::npos) return chain;
        // On ne descend que dans un cluster : ni dans un tableau de clusters, dont il faudrait un élément, ni ailleurs.
        const TypeInfo* inner = f->type.base == Base::Cluster && f->type.rank == 0 ? findType(f->type) : nullptr;
        const std::string rest = names + "." + path.substr(dot + 1);
        if (!inner || inner->isEnum) {
            return fail(f->type.base == Base::Cluster && f->type.rank > 0
                            ? "« " + names + " » est un tableau de clusters : ses champs ne se désignent pas sans un indice. Retirez « " + rest + " » du nœud, ou indexez le tableau d'abord."
                            : "« " + names + " » n'est pas un cluster : « " + rest + " » ne désigne rien. Retirez-le du nœud.");
        }
        at = inner;
        start = dot + 1;
    }
}

bool ProjectAnalysis::derives(const std::string& derived, const std::string& base) const
{
    if (derived == base) return true;
    const TypeInfo* t = findType(derived);
    if (!t || !t->isClass) return false;
    return std::find(t->ancestors.begin(), t->ancestors.end(), base) != t->ancestors.end() ||
           std::find(t->allInterfaces.begin(), t->allInterfaces.end(), base) != t->allInterfaces.end();
}

const FieldInfo* ProjectAnalysis::classField(const TypeInfo& t, const std::string& item) const
{
    const std::size_t slash = item.find('/');
    if (slash == std::string::npos) return t.field(item);
    const std::string owner = item.substr(0, slash);
    const std::string id = item.substr(slash + 1);
    if (owner == t.id) return t.field(id);
    for (const std::string& name : t.ancestors) {
        const TypeInfo* at = findType(name);
        if (at && at->id == owner) return at->field(id);
    }
    return nullptr;
}

bool ViInstance::ok() const
{
    for (const Diagnostic& d : diagnostics)
        if (d.severity == "error") return false;
    return true;
}

const ViInstance* ProjectAnalysis::instance(const std::string& vi, const std::string& key) const
{
    const auto it = instances.find(vi);
    if (it == instances.end()) return nullptr;
    for (const ViInstance& i : it->second)
        if (i.key == key) return &i;
    return nullptr;
}

const std::vector<std::pair<std::string, std::string>>& specializeKinds()
{
    static const std::vector<std::pair<std::string, std::string>> kinds = {
        {"int", "entier"}, {"signed", "entier signé"}, {"unsigned", "entier non signé"}, {"float", "flottant"},
        {"number", "nombre réel"}, {"complex", "complexe"}, {"bool", "booléen"}, {"string", "chaîne"},
        {"enum", "énumération"}, {"cluster", "cluster"}, {"array", "tableau"}, {"dict", "dictionnaire"},
        {"image", "image"}, {"sound", "son"}, {"matrix", "matrice"},
    };
    return kinds;
}

std::string specializeFrameLabel(const Diagram& frame)
{
    std::string s;
    for (const Json& v : frame.values.items()) {
        if (!v.isString()) continue;
        std::string name = v.asString();
        for (const auto& k : specializeKinds())
            if (k.first == name) name = k.second;
        s += (s.empty() ? "" : ", ") + name;
    }
    if (frame.isDefault) s += s.empty() ? "défaut" : ", défaut";
    return s.empty() ? "sans type" : s;
}

bool eventGives(const std::vector<EventWish>& events, const std::string& pin)
{
    return std::any_of(events.begin(), events.end(), [&](const EventWish& w) {
        const IhmGesture* gesture = ihmGesture(w.kind);
        if (!gesture) return false;
        if (pin == kPinEventX || pin == kPinEventY) return w.kind == "click" || w.kind == "double";
        if (pin == kPinEventRow || pin == kPinEventCol) return gesture->form == std::string("table");
        if (pin == kPinEventName) return *gesture->form != '\0';
        return pin == kPinEventKey ? w.kind == "key" : pin == kPinEventWhat;
    });
}

bool holds(const NodeInfo& info, const LineCondition& c)
{
    const Json& props = info.node->props;
    const ParamDef* param = info.block->param(c.id);
    const PinDef* pin = param ? nullptr : info.block->input(c.id);
    const auto wired = pin ? info.in.find(c.id) : info.in.end();
    const Json& def = param ? param->def : pin->def;
    const std::string value = (props.has(c.id) && (param || pin->edit) ? props[c.id] : def).dumpInline();
    if (!c.values.empty()) return std::any_of(c.values.begin(), c.values.end(), [&](const Json& v) { return v.dumpInline() == value; });
    return ((wired != info.in.end() && wired->second.connected) || value != def.dumpInline()) != c.absent;
}

bool ProjectAnalysis::hasErrors(const std::string& vi) const
{
    for (const Diagnostic& d : diagnostics)
        if (d.severity == "error" && d.vi == vi) return true;
    return false;
}

std::vector<std::string> ProjectAnalysis::closure(const std::string& root) const
{
    std::vector<std::string> out;
    std::set<std::string> seen;
    // Parcours en profondeur, appelés d'abord.
    struct Walker {
        const ProjectAnalysis& a;
        std::vector<std::string>& out;
        std::set<std::string>& seen;
        void visit(const std::string& name)
        {
            const auto it = a.vis.find(name);
            if (it == a.vis.end() || !seen.insert(name).second) return;
            for (const std::string& callee : it->second.liveCallees) visit(callee);
            out.push_back(name);
        }
    } walker{*this, out, seen};
    walker.visit(root);
    return out;
}

namespace {
Json variableJson(const VarInfo& v)
{
    Json j = Json::object();
    j.set("name", v.name);
    j.set("scope", v.scope);
    j.set("type", typeId(v.type));
    j.set("ident", v.ident);
    j.set("reads", v.reads);
    j.set("writes", v.writes);
    if (v.constant) j.set("const", true);
    if (v.shared) j.set("shared", true);   // partagée entre des tâches (0.29)
    pathJson(v, j);   // une commande de l'IHM le fait choisir
    return j;
}
}  // namespace

void pathJson(const VarInfo& v, Json& j)
{
    if (v.path.empty() || v.type != Type::String) return;
    j.set("path", v.path);
    if (v.files.empty()) return;
    Json files = Json::array();
    for (const std::string& f : v.files) files.push(f);
    j.set("files", files);
}

namespace {
// Les lignes d'une liste de macros (0.28) : [sans FL_DEBUG, avec FL_DEBUG] chacune.
Json livesJson(const std::vector<std::pair<bool, bool>>& lives)
{
    Json out = Json::array();
    for (const auto& l : lives) {
        Json pair = Json::array();
        pair.push(l.first);
        pair.push(l.second);
        out.push(pair);
    }
    return out;
}

// Ce que chaque cible d'un nœud de l'IHM offre : { cible : [sortes, ou méthodes] }. Une cible qui n'offre rien n'y est pas.
Json offeredJson(const std::map<std::string, std::vector<std::string>>& offered)
{
    Json out = Json::object();
    for (const auto& kv : offered) {
        if (kv.second.empty()) continue;
        Json list = Json::array();
        for (const std::string& one : kv.second) list.push(Json(one));
        out.set(kv.first, list);
    }
    return out;
}
}  // namespace

Json ProjectAnalysis::toJson() const
{
    Json diags = Json::array();
    for (const Diagnostic& d : diagnostics) diags.push(d.toJson());

    Json visJson = Json::object();
    for (const auto& kv : vis) {
        const ViAnalysis& va = kv.second;
        // Type de chaque broche : « nœud.broche », et « nœud:broche » pour la face intérieure d'une
        // structure (un tunnel indexé n'a pas le même type des deux côtés du bord). Conversions
        // implicites : « nœud.broche » sur une entrée ou sur la face extérieure d'une structure,
        // « nœud.broche@cadre » sur sa face intérieure.
        Json pins = Json::object();
        Json coerced = Json::array();
        for (const auto& nk : va.nodes) {
            const NodeInfo& info = nk.second;
            for (const auto& ik : info.in) {
                pins.set(nk.first + "." + ik.first, typeId(ik.second.type));
                if (ik.second.coerced) coerced.push(nk.first + "." + ik.first);
            }
            for (const auto& sk : info.innerOut) {
                // La valeur d'un événement (format 46) n'a pas le même type d'un cadre à l'autre : dite juste après.
                if (info.kind == NodeKind::Event && (sk.first == kPinEventValue || sk.first == kPinEventBefore)) continue;
                pins.set(nk.first + ":" + sk.first, typeId(sk.second));
            }
            // « nœud:value@cadre », « nœud:before@cadre » : le type des commandes que le cadre écoute.
            for (std::size_t f = 0; f < info.eventValue.size(); ++f) {
                for (const char* pin : {kPinEventValue, kPinEventBefore})
                    pins.set(nk.first + ":" + pin + "@" + std::to_string(f), typeId(info.eventValue[f]));
            }
            for (std::size_t f = 0; f < info.innerIn.size(); ++f) {
                for (const auto& ik : info.innerIn[f]) {
                    pins.set(nk.first + ":" + ik.first, typeId(ik.second.type));
                    if (ik.second.coerced) coerced.push(nk.first + "." + ik.first + "@" + std::to_string(f));
                }
            }
            for (const auto& ok : info.out) pins.set(nk.first + "." + ok.first, typeId(ok.second));
        }
        const auto terminals = [](const std::vector<Terminal>& list) {
            Json arr = Json::array();
            for (const Terminal& t : list) {
                Json tj = Json::object();
                tj.set("id", t.id);
                tj.set("name", t.name);
                tj.set("ident", t.ident);
                tj.set("type", typeId(t.type));
                tj.set("written", t.written);   // une entrée où le VI écrit est passée par copie
                if (t.inout) tj.set("inout", true);   // entrée et sortie : une broche de chaque côté de l'appel
                if (t.texted) tj.set("texted", true);   // « Texte de l'argument » en lit le texte (0.55)
                if (t.repeats) {
                    // Entrée répétable (0.18) : comme l'entrée répétable d'un bloc, pour l'éditeur (blocks.js).
                    Json r = Json::object();
                    r.set("max", kViRepeatMax);
                    r.set("default", kViRepeatDefault);
                    tj.set("repeat", r);
                }
                if (!t.values.empty()) {
                    Json values = Json::array();
                    for (const Json& v : t.values) values.push(v);
                    tj.set("values", values);
                }
                if (!t.path.empty()) {
                    // L'entrée attend un chemin du disque : comme l'entrée d'un bloc, pour l'éditeur (paths.js).
                    tj.set("path", t.path);
                    if (!t.files.empty()) {
                        Json files = Json::array();
                        for (const std::string& f : t.files) files.push(f);
                        tj.set("files", files);
                    }
                }
                if (t.ihm) tj.set("ihm", true);   // l'entrée attend l'ID d'un élément de l'IHM (format 54)
                arr.push(tj);
            }
            return arr;
        };
        Json iface = Json::object();
        iface.set("inputs", terminals(va.iface.inputs));
        iface.set("outputs", terminals(va.iface.outputs));
        if (!va.iface.form.empty()) iface.set("form", va.iface.form);   // forme variadique (0.22)
        if (va.iface.callSite) iface.set("callSite", true);              // « Lieu de l'appel » (0.55)

        Json order = Json::array();
        for (const std::string& id : va.order) order.push(id);

        // Variables : type résolu (utile pour les types automatiques) et nombre d'accès.
        Json vars = Json::object();
        for (const auto& vk : va.vars) vars.set(vk.first, variableJson(vk.second));
        // Rang d'exécution de chaque nœud dans son cadre.
        Json sequence = Json::object();
        for (const auto& sk : va.sequence) sequence.set(sk.first, sk.second);

        Json callees = Json::array();
        for (const std::string& callee : va.callees) callees.push(callee);

        Json vj = Json::object();
        vj.set("ok", va.ok);
        vj.set("funcName", va.iface.funcName);
        // La surcharge (0.45) : le nom de la fonction, s'il n'est pas celui du fichier, et les clés de ses surcharges.
        if (va.iface.fn != kv.first.substr(kv.first.find(':') == std::string::npos ? 0 : kv.first.find(':') + 1) || !va.iface.overloads.empty())
            vj.set("fn", va.iface.fn);
        if (!va.iface.callName.empty() && va.iface.callName != va.iface.funcName) vj.set("callName", va.iface.callName);
        if (!va.iface.overloads.empty()) {
            Json overloads = Json::array();
            for (const std::string& key : va.iface.overloads) overloads.push(Json(key));
            vj.set("overloads", overloads);
        }
        vj.set("interface", iface);
        // Un VI générique (0.55) : ses instances, celles que le programme exécute, avec le type T, les appels qui l'emploient,
        // et le nom C++ de T.
        if (va.iface.generic) {
            vj.set("generic", true);
            Json list = Json::array();
            const auto found = instances.find(kv.first);
            if (found != instances.end()) {
                for (const ViInstance& inst : found->second) {
                    if (!inst.live) continue;
                    Json ij = Json::object();
                    ij.set("type", inst.key);
                    ij.set("cpp", cppType(inst.param));
                    ij.set("ok", inst.ok());
                    Json callers = Json::array();
                    for (const std::string& c : inst.callers) callers.push(Json(c));
                    ij.set("callers", callers);
                    // Ses structures de spécialisation (0.57) : le cadre que T y choisit, −1 si aucun.
                    Json frames = Json::object();
                    for (const auto& nk : inst.analysis.nodes)
                        if (nk.second.kind == NodeKind::Specialize) frames.set(nk.first, Json(static_cast<double>(nk.second.chosen)));
                    if (frames.size() > 0) ij.set("frames", frames);
                    list.push(ij);
                }
            }
            vj.set("instances", list);
        }
        // Les appels d'un VI générique (0.55) qu'il contient : par nœud, le type T de l'appel et son nom C++.
        Json calls = Json::object();
        for (const auto& nk : va.nodes) {
            if (nk.second.instance.empty()) continue;
            Json cj = Json::object();
            cj.set("type", nk.second.instance);
            cj.set("cpp", cppType(nk.second.generic));
            calls.set(nk.first, cj);
        }
        if (calls.size() > 0) vj.set("genericCalls", calls);
        // Les opérateurs des classes (0.46) : ceux que chaque bloc applique, par nœud ; et celui que ce membre définit.
        Json operators = Json::object();
        for (const auto& nk : va.nodes) {
            if (nk.second.operators.empty()) continue;
            Json keys = Json::array();
            for (const std::string& key : nk.second.operators) keys.push(Json(key));
            operators.set(nk.first, keys);
        }
        if (operators.size() > 0) vj.set("operators", operators);
        if (!va.iface.op.empty()) vj.set("op", va.iface.op);
        // Les membres de classe (0.47) : une méthode de classe, une méthode constante.
        if (va.iface.isStatic) vj.set("static", true);
        if (va.iface.isConst) vj.set("const", true);
        vj.set("callees", callees);
        vj.set("pins", pins);
        vj.set("coerced", coerced);
        vj.set("order", order);
        vj.set("vars", vars);
        vj.set("sequence", sequence);
        // Désactivations selon une condition (0.25) : [sans FL_DEBUG, avec FL_DEBUG].
        Json conditions = Json::object();
        for (const auto& ck : va.conditions) {
            Json pair = Json::array();
            pair.push(ck.second.first);
            pair.push(ck.second.second);
            conditions.set(ck.first, pair);
        }
        if (!va.conditions.empty()) vj.set("conditions", conditions);
        if (!va.macroLive.empty()) vj.set("macroLive", livesJson(va.macroLive));
        // Ce que les IHM montrent de ses variables et de ses décors (format 47) : les sortes de leurs éléments, d'où
        // l'éditeur tire les réglages qu'un nœud « Propriétés » offre ; et leurs méthodes, qu'offre un nœud « Méthode »
        // (format 52).
        if (!va.ihmVars.empty() || !va.ihmDecors.empty() || !va.ihmIds.empty()) {
            const Json shownVars = offeredJson(va.ihmVars);
            Json decors = Json::object();
            for (const auto& dk : va.ihmDecors) decors.set(dk.first, Json(dk.second));
            Json ij = Json::object();
            ij.set("vars", shownVars);
            ij.set("decors", decors);
            ij.set("methods", offeredJson(va.ihmMethods));
            if (!va.ihmIds.empty()) {
                Json ids = Json::array();
                for (const auto& id : va.ihmIds) ids.push(id.first);
                ij.set("ids", ids);
            }
            vj.set("ihm", ij);
        }
        visJson.set(kv.first, vj);
    }

    Json globalsJson = Json::object();
    for (const auto& gk : globals) {
        Json gj = variableJson(gk.second);
        // Sur une IHM : les VI dont la face-avant la montre, et la vue web si elle la lie. Absents d'une globale qui n'y est pas.
        if (const auto shown = faces.find(gk.first); shown != faces.end()) {
            Json list = Json::array();
            for (const std::string& vi : shown->second) list.push(vi);
            gj.set("faces", list);
        }
        if (viewed.count(gk.first)) gj.set("view", true);
        // Les VI dont un nœud « Propriétés » la vise (format 47). Absent d'une globale qu'aucun ne vise.
        if (const auto aimed = ihmAimed.find(gk.first); aimed != ihmAimed.end()) {
            Json list = Json::array();
            for (const std::string& vi : aimed->second) list.push(vi);
            gj.set("aimed", list);
        }
        globalsJson.set(gk.first, gj);
    }

    Json out = Json::object();
    out.set("diagnostics", diags);
    out.set("vis", visJson);
    out.set("globals", globalsJson);
    // De même pour les variables globales, et les éléments de la vue web dessinée du projet (format 47) ; et ce qu'un ID reçu
    // sur un fil peut désigner, si un nœud en attend un (format 54).
    if (!ihmGlobals.empty() || !ihmElements.empty() || !ihmNames.empty()) {
        const Json shownGlobals = offeredJson(ihmGlobals);
        Json elements = Json::array();
        for (const IhmNamed& e : ihmElements) {
            Json ej = Json::object();
            ej.set("id", e.id);
            ej.set("kind", e.kind);
            if (!e.var.empty()) ej.set("var", e.var);
            // Les VI dont un nœud « Propriétés » le vise par son nom. Absent d'un élément qu'aucun ne vise.
            if (!e.aimed.empty()) {
                Json list = Json::array();
                for (const std::string& vi : e.aimed) list.push(vi);
                ej.set("aimed", list);
            }
            elements.push(ej);
        }
        Json ij = Json::object();
        ij.set("globals", shownGlobals);
        ij.set("elements", elements);
        ij.set("methods", offeredJson(ihmMethods));
        if (!ihmNames.empty()) {
            Json names = Json::array();
            for (const std::string& name : ihmNames) names.push(name);
            ij.set("names", names);
        }
        out.set("ihm", ij);
    }
    // Les types du projet (0.38) : le nom C++ de chaque struct et de chacun de ses membres, par nom de type et
    // identifiant de champ. Absent d'un projet sans type : sa vérification reste celle d'avant.
    if (!types.empty()) {
        Json typesJson = Json::object();
        for (const TypeInfo& t : types) {
            Json fields = Json::object();
            for (const FieldInfo& f : t.fields) fields.set(f.id, f.ident);
            Json tj = Json::object();
            tj.set("ident", t.ident);
            if (t.isEnum) {
                // Une énumération (0.39) : le nom C++ de chacune de ses valeurs, par identifiant.
                Json values = Json::object();
                for (const ValueInfo& v : t.values) values.set(v.id, v.ident);
                tj.set("kind", "enum");
                tj.set("values", values);
            } else {
                tj.set("fields", fields);
            }
            if (t.isClass) {
                // Une classe (0.41) : le nom C++ de la fonction de chacun de ses membres, par nom de membre.
                Json members = Json::object();
                for (const std::string& key : t.members) {
                    const auto it = vis.find(key);
                    if (it != vis.end()) members.set(key.substr(key.find(':') + 1), it->second.iface.member);
                }
                tj.set("kind", "class");
                tj.set("members", members);
                // Les accesseurs de ses attributs (0.42), par identifiant d'attribut : le nom de son getter, de son setter.
                Json accessors = Json::object();
                for (const FieldInfo& f : t.fields) {
                    if (f.getter.empty() && f.setter.empty()) continue;
                    Json aj = Json::object();
                    if (!f.getter.empty()) aj.set("get", f.getter);
                    if (!f.setter.empty()) aj.set("set", f.setter);
                    accessors.set(f.id, aj);
                }
                if (accessors.size() > 0) tj.set("accessors", accessors);
                // L'héritage (0.44) : interface, base, ancêtres, interfaces implémentées, abstraite et pourquoi, et les
                // méthodes qui en redéfinissent une, par nom de membre : la clé de celle qu'elles redéfinissent.
                if (t.isInterface) tj.set("interface", true);
                if (!t.base.empty()) tj.set("base", t.base);
                const auto names = [](const std::vector<std::string>& list) {
                    Json arr = Json::array();
                    for (const std::string& s : list) arr.push(Json(s));
                    return arr;
                };
                if (!t.ancestors.empty()) tj.set("ancestors", names(t.ancestors));
                if (!t.allInterfaces.empty()) tj.set("interfaces", names(t.allInterfaces));
                if (t.isAbstract) tj.set("abstract", true);
                if (!t.missing.empty()) tj.set("missing", names(t.missing));
                // Finale, à instance unique (0.47).
                if (t.isFinal) tj.set("final", true);
                if (t.isSingleton) tj.set("singleton", true);
                if (!t.overrides.empty()) {
                    Json overrides = Json::object();
                    for (const auto& ok : t.overrides) overrides.set(ok.first, ok.second);
                    tj.set("overrides", overrides);
                }
            }
            typesJson.set(t.name, tj);
        }
        out.set("types", typesJson);
    }
    if (!macroLive.empty()) out.set("macroLive", livesJson(macroLive));
    // Une bibliothèque : ce que chaque VI devient, ou pourquoi il ne s'exporte pas ; la fiche du VI le montre.
    if (!exportable.empty()) {
        Json exportsJson = Json::object();
        for (const auto& kv : exportable) {
            Json ej = Json::object();
            ej.set("name", kv.second.first);
            if (!kv.second.second.empty()) ej.set("why", kv.second.second);
            exportsJson.set(kv.first, ej);
        }
        out.set("exportable", exportsJson);
    }
    return out;
}

const Terminal* ViInterface::repeatedInput() const
{
    for (const Terminal& t : inputs)
        if (t.repeats) return &t;
    return nullptr;
}

const Terminal* ViInterface::repeatedOutput() const
{
    for (const Terminal& t : outputs)
        if (t.repeats) return &t;
    return nullptr;
}

namespace {

const PinDef* findPin(const std::vector<PinDef>& pins, const std::string& id)
{
    for (const PinDef& p : pins)
        if (p.id == id) return &p;
    return nullptr;
}

// Une valeur de matrice, telle qu'un VI l'enregistre : un tableau de lignes de nombres, toutes de même
// longueur (0.19).
bool isMatrixValue(const Json& v)
{
    if (!v.isArray()) return false;
    std::size_t cols = 0;
    for (std::size_t i = 0; i < v.size(); ++i) {
        const Json& row = v.at(i);
        if (!row.isArray()) return false;
        if (i == 0) cols = row.size();
        else if (row.size() != cols) return false;
        for (const Json& x : row.items())
            if (!x.isNumber()) return false;
    }
    return true;
}

PinDef makePin(const std::string& id, const std::string& name, Type type)
{
    PinDef p;
    p.id = id;
    p.name = name;
    p.type = type;
    return p;
}

// Un appel de VI dans le texte d'un nœud de code (0.55) : le nom de la fonction, et le texte entre chevrons qui le suit,
// sans les espaces de ses bords, s'il y en a (vi_Carre<float>).
struct NamedCall {
    std::string ident;
    std::string args;
    bool explicitArgs = false;
};

// Les appels de VI d'un texte de C++ (0.55) : chaque identifiant que « names » connaît, hors des commentaires, des chaînes et
// des caractères, dans l'ordre du texte.
std::vector<NamedCall> namedCalls(const std::string& code, const std::map<std::string, std::vector<std::string>>& names)
{
    std::vector<NamedCall> out;
    const auto isIdent = [](char c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_'; };
    const std::size_t n = code.size();
    for (std::size_t i = 0; i < n;) {
        const char c = code[i];
        if (c == '/' && i + 1 < n && code[i + 1] == '/') {
            const std::size_t end = code.find('\n', i);
            if (end == std::string::npos) break;
            i = end + 1;
        } else if (c == '/' && i + 1 < n && code[i + 1] == '*') {
            const std::size_t end = code.find("*/", i + 2);
            if (end == std::string::npos) break;
            i = end + 2;
        } else if (c == '"' || c == '\'') {
            for (++i; i < n && code[i] != c && code[i] != '\n'; ++i)
                if (code[i] == '\\') ++i;
            ++i;
        } else if (isIdent(c)) {
            std::size_t end = i;
            while (end < n && isIdent(code[end])) ++end;
            const std::string word = code.substr(i, end - i);
            // Un nombre (1e5, 0x1F) n'est pas un nom ; ni ce qui suit « . » ou « -> » (un membre), ni « :: » (un espace de noms).
            const bool member = (i > 0 && code[i - 1] == '.') || (i > 1 && code.compare(i - 2, 2, "->") == 0) ||
                                (i > 1 && code.compare(i - 2, 2, "::") == 0);
            if (!(c >= '0' && c <= '9') && !member && names.count(word)) {
                NamedCall call;
                call.ident = word;
                std::size_t k = end;
                while (k < n && (code[k] == ' ' || code[k] == '\t')) ++k;
                if (k < n && code[k] == '<') {
                    int depth = 0;
                    std::size_t j = k;
                    for (; j < n; ++j) {
                        if (code[j] == '<' || code[j] == '(') ++depth;
                        else if (code[j] == '>' || code[j] == ')') --depth;
                        if (depth == 0 || code[j] == ';' || code[j] == '\n') break;
                    }
                    if (j < n && depth == 0 && code[j] == '>') {
                        call.explicitArgs = true;
                        call.args = trim(code.substr(k + 1, j - k - 1));
                        end = j + 1;
                    }
                }
                out.push_back(call);
            }
            i = end;
        } else {
            ++i;
        }
    }
    return out;
}

// Identifiant C++ d'une variable. Le préfixe « vi_ » est réservé aux fonctions générées : une
// variable de ce nom masquerait l'appel d'un sous-VI.
std::string variableIdent(const std::string& name, const char* fallback)
{
    std::string id = cppIdent(name, fallback);
    if (startsWith(id, "vi_")) id = "p_" + id;
    return id;
}

bool isWrite(const Node& n)
{
    return n.props["access"].asString() == kAccessWrite;
}

// « la boucle While », « la boucle For », « la condition » : pour les messages.
std::string structureName(NodeKind kind)
{
    switch (kind) {
        case NodeKind::While: return "la boucle While";
        case NodeKind::For: return "la boucle For";
        case NodeKind::Sequence: return "la séquence";
        case NodeKind::Disable: return "la structure de désactivation";
        case NodeKind::Timed: return "la boucle cadencée";
        case NodeKind::Try: return "la gestion d'erreur";
        case NodeKind::Task: return "la tâche";
        case NodeKind::Exclusive: return "la section exclusive";
        case NodeKind::Specialize: return "la structure de spécialisation";
        case NodeKind::Event: return "la structure d'événements";
        default: break;
    }
    return "la condition";
}

// Ce que le texte d'un nœud de code ne peut pas contenir sans défaire le code qui l'entoure : une
// accolade, une parenthèse ou un crochet dépareillés, un commentaire « /* » ou une chaîne brute restés
// ouverts, une dernière ligne finie par « \ ». Le compilateur le dirait aussi, mais en accusant les
// blocs qui suivent. La lecture est lexicale : commentaires, chaînes, caractères et séparateurs de
// chiffres (1'000) sont reconnus. Rend le défaut et sa ligne, ou une chaîne vide.
//
// Un texte qui porte une directive autre que #include n'est pas vérifié : le préprocesseur peut y
// retirer ou y ajouter ce qui ne se voit pas.
std::string codeTextFault(const std::string& text, int& line)
{
    const auto isWord = [](char c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_'; };
    for (const std::string& raw : split(text, '\n')) {
        std::string s = trim(raw);
        if (s.empty() || s[0] != '#') continue;
        s = trim(s.substr(1));
        if (!startsWith(s, "include")) return std::string();
    }
    const auto nameOf = [](char c) {
        return c == '{' || c == '}' ? "une accolade" : (c == '(' || c == ')' ? "une parenthèse" : "un crochet");
    };
    std::vector<std::pair<char, int>> open;   // ce qui est ouvert, et à quelle ligne
    int ln = 1;
    const std::size_t n = text.size();
    for (std::size_t i = 0; i < n; ++i) {
        const char c = text[i];
        if (c == '\n') {
            ++ln;
        } else if (c == '/' && i + 1 < n && text[i + 1] == '/') {
            while (i + 1 < n && text[i + 1] != '\n') ++i;
        } else if (c == '/' && i + 1 < n && text[i + 1] == '*') {
            const std::size_t end = text.find("*/", i + 2);
            if (end == std::string::npos) {
                line = ln;
                return "Le commentaire ouvert par « /* » n'est pas fermé.";
            }
            for (std::size_t k = i; k < end; ++k) ln += text[k] == '\n' ? 1 : 0;
            i = end + 1;
        } else if (c == '"' && i > 0 && text[i - 1] == 'R') {
            // Chaîne brute : R"repère( ... )repère", sur autant de lignes qu'on veut.
            const std::size_t paren = text.find('(', i + 1);
            const std::string closing = paren == std::string::npos ? std::string() : ")" + text.substr(i + 1, paren - i - 1) + "\"";
            const std::size_t end = closing.empty() || closing.size() > 18 ? std::string::npos : text.find(closing, paren + 1);
            if (end == std::string::npos) {
                line = ln;
                return "La chaîne brute ouverte par « R\" » n'est pas fermée.";
            }
            for (std::size_t k = i; k < end; ++k) ln += text[k] == '\n' ? 1 : 0;
            i = end + closing.size() - 1;
        } else if (c == '"' || c == '\'') {
            // Dans un nombre, une apostrophe sépare des chiffres : 1'000'000, 0xFF'FF. Après un préfixe
            // (L'a', u8'a'), elle ouvre un caractère : on regarde par quoi commence le mot qui la précède.
            if (c == '\'' && i > 0 && isWord(text[i - 1])) {
                std::size_t start = i;
                while (start > 0 && isWord(text[start - 1])) --start;
                if (text[start] >= '0' && text[start] <= '9') continue;
            }
            // Une chaîne ou un caractère : jusqu'à son guillemet, ou à la fin de la ligne s'il manque.
            for (++i; i < n && text[i] != c && text[i] != '\n'; ++i)
                if (text[i] == '\\' && i + 1 < n && text[i + 1] != '\n') ++i;
            if (i < n && text[i] == '\n') ++ln;
        } else if (c == '{' || c == '(' || c == '[') {
            open.push_back({c, ln});
        } else if (c == '}' || c == ')' || c == ']') {
            const char wanted = c == '}' ? '{' : (c == ')' ? '(' : '[');
            line = ln;
            if (open.empty())
                return std::string("« ") + c + " » ferme " + nameOf(c) + " que ce code n'a pas " + (c == ']' ? "ouvert." : "ouverte.");
            if (open.back().first != wanted)
                return std::string("« ") + c + " » arrive avant la fermeture de « " + open.back().first + " », " +
                       (open.back().first == '[' ? "ouvert" : "ouverte") + " ligne " + std::to_string(open.back().second) + ".";
            open.pop_back();
        }
    }
    if (!open.empty()) {
        line = open.back().second;
        return std::string("« ") + open.back().first + " » ouvre " + nameOf(open.back().first) + " que ce code ne ferme pas.";
    }
    std::string last = text;
    while (!last.empty() && (last.back() == '\n' || last.back() == '\r' || last.back() == ' ' || last.back() == '\t')) last.pop_back();
    if (!last.empty() && last.back() == '\\') {
        line = 1 + static_cast<int>(std::count(last.begin(), last.end(), '\n'));
        return "La dernière ligne se termine par « \\ » : elle s'attacherait la suite du programme.";
    }
    return std::string();
}

// Un cadre a un contenu dès qu'il porte un fil, ou un nœud autre qu'un commentaire.
bool hasContent(const Diagram& d)
{
    if (!d.wires.empty()) return true;
    for (const Node& n : d.nodes)
        if (n.type != kNodeComment) return true;
    return false;
}

// Une condition aiguille sur un booléen tant qu'aucun de ses cas ne porte de valeur ni n'est le cas
// par défaut ; sinon sur des entiers ou des chaînes, selon ce que sont ses valeurs.
// Nature du sélecteur d'une condition. Elle est écrite dans props.selector (« bool », « int », « string », ou
// « enum », 0.39) ; à défaut elle se déduit des cas : sans valeur ni cas par défaut, un booléen ; sinon
// une chaîne dès qu'une valeur en est une, un entier autrement.
CaseKind caseKindOf(const Node& n)
{
    const std::string declared = n.props["selector"].asString();
    if (declared == "bool") return CaseKind::Bool;
    if (declared == "int") return CaseKind::Int;
    if (declared == "string") return CaseKind::String;
    if (declared == "enum") return CaseKind::Enum;   // 0.39 : les noms de l'énumération que dit props.type
    bool valued = false;
    bool strings = false;
    for (const Diagram& frame : n.frames) {
        valued = valued || frame.values.isArray() || frame.isDefault;
        for (const Json& v : frame.values.items()) strings = strings || v.isString();
    }
    if (!valued) return CaseKind::Bool;
    return strings ? CaseKind::String : CaseKind::Int;
}

// Valeur d'un cas telle qu'on la lit dans un message : 3, ou « texte ».
std::string caseValueText(const Json& v)
{
    return v.isString() ? "« " + v.asString() + " »" : v.dumpInline();
}

class Analyzer {
public:
    Analyzer(const Project& project, ProjectAnalysis& result) : project_(project), result_(result) {}

    void run()
    {
        for (const std::string& w : project_.warnings) report("warning", "", "", "", "", w);

        if (project_.vis.empty()) {
            report("warning", "", "", "", "", "Le projet ne contient aucun VI.");
        } else if (project_.isLibrary()) {
            // Une bibliothèque n'a pas besoin d'un VI principal : elle exporte des VI (checkExports).
        } else if (project_.mainVi.empty()) {
            report("error", "", "", "", "", "Aucun VI principal n'est défini pour ce projet.");
        } else if (!project_.vis.count(project_.mainVi)) {
            report("error", "", "", "", "", "Le VI principal « " + project_.mainVi + " » n'existe pas dans le projet.");
        }

        buildTypes();
        buildClasses();
        buildGlobals();
        // Les macros du projet, puis celles de chaque VI à leur suite, lues sans puis avec FL_DEBUG (0.28).
        projectWorlds_ = checkMacros("", project_.macros, startMacros(project_, false), startMacros(project_, true), result_.macroLive);
        checkOptionDefines();
        // fl_globals.h, que les VI incluent après fl_macros.h, déclare toutes les globales : aucune ne peut
        // s'écrire comme une macro active du projet, quelle que soit la branche qui la définit.
        const std::set<std::string> projectNames = projectMacroNames(project_);
        for (const auto& gk : result_.globals) {
            const std::string bare = gk.second.ident.substr(gk.second.ident.rfind(':') + 1);
            if (projectNames.count(bare))
                error("", "", "La variable globale « " + gk.second.name + " » s'écrit « " + bare +
                                  " » en C++, comme une macro du projet : le #define la remplacerait dans le code. Renommez l'une ou l'autre.");
        }
        // De même les types (0.38) : le code des VI, écrit après fl_macros.h, nomme leurs structs et leurs membres.
        const std::size_t beforeTypes = result_.diagnostics.size();
        for (const TypeInfo& t : result_.types) {
            if (projectNames.count(t.ident))
                error("", "", "Le type « " + t.name + " » s'écrit « " + t.ident +
                                  " » en C++, comme une macro du projet : le #define le remplacerait dans le code. Renommez l'un ou l'autre.");
            for (const FieldInfo& f : t.fields)
                if (projectNames.count(f.ident))
                    error("", "", "Le champ « " + f.name + " » du type « " + t.name + " » s'écrit « " + f.ident +
                                      " » en C++, comme une macro du projet : le #define le remplacerait dans le code. Renommez l'un ou l'autre.");
            for (const ValueInfo& v : t.values)
                if (projectNames.count(v.ident))
                    error("", "", "La valeur « " + v.name + " » de l'énumération « " + t.name + " » s'écrit « " + v.ident +
                                      " » en C++, comme une macro du projet : le #define la remplacerait dans le code. Renommez l'une ou l'autre.");
        }
        result_.typesOk = result_.typesOk && result_.diagnostics.size() == beforeTypes;
        for (const auto& kv : project_.vis)
            viWorlds_[kv.first] = checkMacros(kv.first, kv.second.macros, projectWorlds_.first, projectWorlds_.second, result_.vis[kv.first].macroLive);
        // Les noms des fonctions d'abord (0.55 : un nœud de code appelle un VI par son nom, et l'interface de chaque VI compte les
        // VI qu'il appelle), puis les interfaces.
        std::set<std::string> funcNames;
        for (const auto& kv : project_.vis) {
            // Un membre de classe (0.41) : sa fonction est un membre de la classe ; son fichier, cls_<Classe>_<membre>.
            if (const auto m = memberIdents_.find(kv.first); m != memberIdents_.end()) {
                ViInterface& iface = result_.vis[kv.first].iface;
                iface.owner = m->second.first;
                iface.member = m->second.second;
                // Un opérateur (0.46) : son fichier se nomme d'après lui, cls_<Classe>_operateur_plus.
                if (kv.second.isOperator()) iface.op = kv.second.op;
                // Une méthode de classe, une méthode constante (0.47).
                iface.isStatic = kv.second.isStatic;
                iface.isConst = kv.second.isConst;
                const std::string part = iface.op.empty() ? iface.member : "operateur_" + operatorAscii(iface.op);
                std::string name = "cls_" + iface.owner + "_" + part;
                for (int k = 2; !funcNames.insert(name).second; ++k) name = "cls_" + iface.owner + "_" + part + "_" + std::to_string(k);
                iface.funcName = name;
                continue;
            }
            std::string base = "vi_" + asciiIdent(kv.first);
            if (base == "vi_") base = "vi_sans_nom";
            std::string name = base;
            for (int k = 2; !funcNames.insert(name).second; ++k) name = base + "_" + std::to_string(k);
            result_.vis[kv.first].iface.funcName = name;
        }
        // Les VI surchargés (0.45) : ceux de même nom de fonction partagent celui de la fonction C++, le nom de fichier du VI
        // qui porte ce nom s'il y en a un, sinon vi_<Fonction>. Chacun garde ses fichiers ; l'en-tête de chacun déclare sa
        // surcharge, et un appel, qui inclut celui du VI qu'il appelle, la trouve d'après le type de ses arguments.
        std::map<std::string, std::vector<std::string>> groups;
        for (const auto& kv : project_.vis) {
            ViInterface& iface = result_.vis[kv.first].iface;
            iface.fn = kv.second.function();
            if (!kv.second.isMember()) groups[iface.fn].push_back(kv.first);
        }
        for (const auto& g : groups) {
            std::string name;
            if (project_.vis.count(g.first) && !project_.vis.at(g.first).isMember()) {
                name = result_.vis[g.first].iface.funcName;
            } else {
                std::string base = "vi_" + asciiIdent(g.first);
                if (base == "vi_") base = "vi_sans_nom";
                name = base;
                for (int k = 2; !funcNames.insert(name).second; ++k) name = base + "_" + std::to_string(k);
            }
            for (const std::string& key : g.second) {
                ViInterface& iface = result_.vis[key].iface;
                iface.callName = name;
                if (g.second.size() > 1) iface.overloads = g.second;
            }
            // Le nom par lequel un nœud de code appelle ces VI (0.55) : celui de leur fonction C++.
            codeNames_[name] = g.second;
        }
        for (const auto& kv : project_.vis) buildInterface(kv.second);
        // Valeurs attendues par les entrées : une fois toutes les interfaces connues, celles des sous-VI
        // servant à leurs appelants.
        for (auto& kv : result_.vis) {
            for (Terminal& t : kv.second.iface.inputs) {
                const Expected wanted = expectedValues(kv.first, t.id);
                for (const Json& v : wanted.values)
                    if (isValueOf(t.type, v)) t.values.push_back(v);
                // Un chemin du disque : pour une chaîne seulement, celle que la constante ou la commande d'un appelant donne.
                if (t.type == Type::String && !t.repeats) {
                    t.path = wanted.path;
                    t.files = wanted.files;
                    t.ihm = wanted.ihm;
                }
            }
        }
        // Les constantes qui sont l'ID d'un élément de l'IHM (format 54), de même.
        for (const auto& kv : project_.vis) collectIds(kv.second.diagram, result_.vis[kv.first].ihmIds);
        // Les variables dont la valeur est un chemin du disque, de même : la commande d'une IHM le fait choisir. Une globale est
        // lue par tous les VI — sauf par celui dont une variable porte son identifiant.
        for (auto& kv : result_.vis) {
            for (auto& vk : kv.second.vars) {
                if (vk.second.scope == "global") continue;
                const Expected wanted = expectedValues(kv.first, vk.first);
                vk.second.path = wanted.path;
                vk.second.files = wanted.files;
            }
        }
        for (auto& gk : result_.globals) {
            Expected wanted;
            for (const auto& kv : project_.vis)
                if (std::none_of(kv.second.variables.begin(), kv.second.variables.end(), [&](const Variable& v) { return v.id == gk.first; }))
                    collectExpected(kv.second.diagram, gk.first, wanted);
            gk.second.path = wanted.path;
            gk.second.files = wanted.files;
        }
        // Les membres de classe (0.47) : méthodes de classe et constantes, classes finales et à instance unique.
        checkClassMembers();
        // Les opérateurs des classes (0.46) : leur forme, que les blocs qui les appliquent lisent pendant l'analyse.
        checkOperators();
        // Les VI génériques (0.55) : ce qui ne va pas avec un modèle de fonction, puis leur état avant toute analyse, d'où part
        // celle de chacune de leurs instances.
        for (const auto& kv : project_.vis) {
            ViAnalysis& va = result_.vis[kv.first];
            if (!va.iface.generic) continue;
            checkGeneric(kv.second, va);
            genericBase_[kv.first] = va;
        }
        for (const auto& kv : project_.vis) visit(kv.first);
        // Les instances des VI génériques (0.55) : celles qu'exécute le programme, leurs fautes dites dans le VI, la forme de
        // leurs sorties automatiques.
        finishInstances();
        checkOperatorCalls();
        // Une méthode constante (0.47) : son diagramme ne change pas l'objet, une fois les fils de chaque nœud connus.
        checkConstMembers();
        // L'héritage (0.44) : les redéfinitions, une fois connues les interfaces de toutes les méthodes ; les classes
        // abstraites l'ont été dès buildClasses, pour qu'« Instancier » le dise.
        checkOverrides();
        // La surcharge (0.45) : des entrées différentes, puis ce que le C++ des classes doit rendre visible.
        checkOverloads();
        findUsings();
        shareBetweenTasks();
        shareInInstances();
        for (const auto& kv : project_.vis) checkMacroClashes(kv.second);
        for (const auto& kv : project_.vis) sayRemarks(kv.first);
        for (auto& kv : result_.vis) kv.second.ok = !result_.hasErrors(kv.first);
    }

private:
    // Un diagramme en cours d'analyse : celui du VI, ou le cadre d'une structure.
    struct Scope {
        NodeInfo* owner = nullptr;                       // structure dont c'est un cadre ; nul pour le VI
        std::map<std::string, const Wire*> incoming;     // "nœud\nbroche" -> fil qui y arrive

        bool owns(const std::string& nodeId) const { return owner && owner->node->id == nodeId; }
    };

    void report(const std::string& severity, const std::string& vi, const std::string& node, const std::string& pin,
                const std::string& wire, const std::string& message)
    {
        if (quietDepth_ > 0) return;   // un cadre d'une structure de spécialisation que rien ne vérifie ici (0.57)
        Diagnostic d;
        // Dans le cadre écarté d'une structure de désactivation, rien n'est généré : une erreur n'y
        // empêche pas de compiler. Elle reste signalée, pour le jour où le cadre sera réactivé.
        const bool muted = deadDepth_ > 0 && severity == "error";
        d.severity = muted ? "warning" : severity;
        d.vi = vi;
        d.node = node;
        d.pin = pin;
        d.wire = wire;
        d.message = muted ? "Code désactivé : " + message : message;
        result_.diagnostics.push_back(d);
    }
    void error(const std::string& vi, const std::string& node, const std::string& message, const std::string& pin = "",
               const std::string& wire = "")
    {
        report("error", vi, node, pin, wire, message);
    }

    // Types nommés du projet (0.38) : les clusters de types.json. Un nom permis et propre à chacun, des champs
    // nommés, d'un type de valeur que le projet connaît ; aucun type qui se contienne lui-même. result_.types
    // les range un type après ceux qu'il contient, avec leurs identifiants C++.
    void buildTypes()
    {
        const std::size_t before = result_.diagnostics.size();
        std::set<std::string> names;
        std::map<std::string, std::string> idents;
        std::map<std::string, TypeInfo> infos;
        for (const TypeDef& t : project_.types) {
            TypeInfo info;
            info.id = t.id;
            info.name = t.name;
            info.description = t.description;
            info.ident = typeIdent(t.name);
            if (t.name.empty()) {
                error("", "", "Un type du projet n'a pas de nom.");
                continue;
            }
            if (!isTypeName(t.name)) {
                error("", "", "Le type « " + t.name + " » ne peut pas porter ce nom : " + kTypeNameRule + ".");
                continue;
            }
            if (!names.insert(t.name).second) {
                error("", "", "Deux types du projet portent le nom « " + t.name + " ».");
                continue;
            }
            const auto clash = idents.insert({info.ident, t.name});
            if (!clash.second)
                error("", "", "Les types « " + clash.first->second + " » et « " + t.name + " » s'écrivent tous deux « " + info.ident +
                                  " » en C++ : donnez-leur des noms plus différents.");
            if (t.isEnum()) {
                // Une énumération (0.39) : des valeurs nommées, chacune avec son entier de 32 bits, qui n'est celui
                // d'aucune autre : une condition aiguille sur elles, et deux noms de même valeur y feraient un seul cas.
                info.isEnum = true;
                if (t.values.empty()) error("", "", "L'énumération « " + t.name + " » n'a aucune valeur : il lui en faut au moins une.");
                std::set<std::string> valueNames, valueIdents;
                std::map<long long, std::string> numbers;
                for (const TypeValue& v : t.values) {
                    ValueInfo vi;
                    vi.id = v.id;
                    vi.name = v.name;
                    vi.value = v.value;
                    vi.description = v.description;
                    const std::string what = "La valeur « " + v.name + " » de l'énumération « " + t.name + " »";
                    if (!isPlainIdent(v.id))
                        error("", "", what + " a un identifiant qui ne convient pas (« " + v.id + " ») : des lettres sans accent, des chiffres ou « _ ».");
                    if (v.name.empty()) error("", "", "Une valeur de l'énumération « " + t.name + " » n'a pas de nom.");
                    else if (!valueNames.insert(v.name).second)
                        error("", "", "Deux valeurs de l'énumération « " + t.name + " » portent le nom « " + v.name + " ».");
                    if (!v.valid || v.value < -2147483648LL || v.value > 2147483647LL) {
                        error("", "", what + " ne vaut pas un entier de 32 bits.");
                        vi.value = 0;
                    } else if (const auto number = numbers.insert({v.value, v.name}); !number.second) {
                        error("", "", "Les valeurs « " + number.first->second + " » et « " + v.name + " » de l'énumération « " + t.name +
                                          " » valent toutes deux " + std::to_string(v.value) + " : chacune a son entier.");
                    }
                    const std::string base = cppIdent(v.name, "valeur");
                    vi.ident = base;
                    for (int k = 2; !valueIdents.insert(vi.ident).second; ++k) vi.ident = base + "_" + std::to_string(k);
                    info.values.push_back(vi);
                }
                infos[t.name] = info;
                continue;
            }
            // Une classe (0.41) a des attributs, qui sont ses champs ; elle peut n'en avoir aucun. Un attribut est une valeur,
            // ou un objet d'une classe du projet, celle-ci comprise : une référence, qui ne contient pas l'objet.
            info.isClass = t.isClass();
            if (info.isClass) {   // l'héritage (0.44), vérifié une fois les types rangés
                info.isInterface = t.isInterface;
                info.base = t.base;
                info.interfaces = t.interfaces;
                info.isFinal = t.isFinal;           // 0.47
                info.isSingleton = t.isSingleton;
            }
            if (t.fields.empty() && !info.isClass) error("", "", "Le type « " + t.name + " » n'a aucun champ : un cluster en a au moins un.");
            std::set<std::string> fieldNames, fieldIdents;
            for (const TypeField& f : t.fields) {
                FieldInfo fi;
                fi.id = f.id;
                fi.name = f.name;
                fi.def = f.def;
                fi.description = f.description;
                fi.isPublic = info.isClass && f.isPublic;
                fi.isProtected = info.isClass && f.isProtected && !f.isPublic;
                fi.isConst = info.isClass && f.isConst;                 // 0.47
                fi.isStatic = info.isClass && (f.isStatic || f.isConst);
                fi.owner = t.name;
                fi.type = typeOf(f.type);
                const std::string what =
                    info.isClass ? "L'attribut « " + f.name + " » de la classe « " + t.name + " »" : "Le champ « " + f.name + " » du type « " + t.name + " »";
                if (!isPlainIdent(f.id) || f.id == "o" || f.id == "out" || f.id == "T")
                    error("", "", what + " a un identifiant qui ne convient pas (« " + f.id + " ») : des lettres sans accent, des chiffres ou « _ », et ni « o », ni « out », ni « T ».");
                if (f.name.empty()) error("", "", (info.isClass ? "Un attribut de la classe « " : "Un champ du type « ") + t.name + " » n'a pas de nom.");
                else if (!fieldNames.insert(f.name).second)
                    error("", "", (info.isClass ? "Deux attributs de la classe « " : "Deux champs du type « ") + t.name + " » portent le nom « " + f.name + " ».");
                if (fi.type.base == Base::Object && fi.type.rank > 0) {
                    error("", "", what + " : un tableau d'objets n'est pas encore permis.");
                    fi.type = Type::F64;
                } else if (const std::string fault = dictTypeFault(fi.type); !fault.empty()) {
                    error("", "", what + " n'a pas de type valide : " + fault + ".");
                    fi.type = Type::F64;
                } else if (!isConcrete(fi.type)) {
                    error("", "", what + " n'a pas de type valide (« " + f.type + " »).");
                    fi.type = Type::F64;
                } else if (fi.type == Type::Image && fi.isConst) {
                    // Une image (0.50) n'a pas de valeur à écrire : une constante d'image resterait vide.
                    error("", "", what + " est une constante : une image n'a pas de valeur à écrire. Faites-en un attribut, ou changez son type.");
                } else if (fi.type == Type::Sound && fi.isConst) {
                    // Un son (0.52) de même.
                    error("", "", what + " est une constante : un son n'a pas de valeur à écrire. Faites-en un attribut, ou changez son type.");
                } else if (isObject(fi.type) && info.isClass && fi.isConst) {
                    // Une constante de classe (0.47) est une valeur : un objet change, et sa référence n'a pas de valeur à écrire.
                    error("", "", what + " est une constante : elle est une valeur (un nombre, un texte, un tableau…), pas un objet. "
                                         "Faites-en un attribut de classe, ou changez son type.");
                    fi.type = Type::F64;
                } else if (isObject(fi.type) && info.isClass) {
                    // un objet : il ne reste qu'à vérifier que sa classe existe, ce que fait la suite
                } else if (isObject(fi.type)) {
                    error("", "", what + " : un objet ne se range pas dans un cluster, dont les champs sont des valeurs.");
                    fi.type = Type::F64;
                } else if (!isValueBase(fi.type.base)) {
                    error("", "", what + " : " + referenceName(fi.type.base) +
                                      (info.isClass ? (referenceFeminine(fi.type.base) ? " n'est pas encore permise" : " n'est pas encore permis") +
                                                          std::string(" comme attribut, qui est une valeur ou un objet.")
                                                    : std::string(" ne se range pas dans un cluster, dont les champs sont des valeurs.")));
                    fi.type = Type::F64;
                }
                if (isNamed(fi.type) && !project_.findType(namedTypeOf(fi.type))) {
                    error("", "", what + " est d'un type que le projet n'a pas : « " + namedTypeOf(fi.type) + " ».");
                    fi.type = Type::F64;
                }
                if (fi.type == Type::Matrix && !isMatrixValue(f.def))
                    error("", "", "La valeur initiale du champ « " + f.name + " » du type « " + t.name +
                                      " » n'est pas une matrice : ses lignes doivent avoir la même longueur.");
                checkNumberDefault(fi.type, f.def, "La valeur initiale du champ « " + f.name + " » du type « " + t.name + " »", "");
                checkDictDefault(fi.type, f.def, "La valeur initiale " + std::string(info.isClass ? "de l'attribut « " : "du champ « ") + f.name + " » " +
                                                     (info.isClass ? "de la classe « " : "du type « ") + t.name + " »", "");
                // L'attribut d'une classe (0.41) se nomme comme le champ d'un cluster, suivi de « _ » : un paramètre du même
                // nom ne le masque pas.
                const std::string base = cppIdent(f.name, info.isClass ? "attribut" : "champ") + (info.isClass ? "_" : "");
                fi.ident = base;
                for (int k = 2; !fieldIdents.insert(fi.ident).second; ++k) fi.ident = base + (info.isClass ? "" : "_") + std::to_string(k);
                info.fields.push_back(fi);
            }
            infos[t.name] = info;
        }
        // L'ordre : un type après ceux que ses champs emploient. Un type qui se contient lui-même, directement
        // ou par un autre, n'a pas de place : il est signalé, et ses champs fautifs écartés du parcours.
        std::set<std::string> done, open;
        const std::function<void(const std::string&)> place = [&](const std::string& name) {
            if (done.count(name)) return;
            open.insert(name);
            TypeInfo& info = infos[name];
            for (FieldInfo& f : info.fields) {
                const std::string inner = namedTypeOf(f.type);
                if (inner.empty() || !infos.count(inner)) continue;
                if (f.type.base == Base::Object) continue;   // un objet (0.41) : une référence, déclarée d'avance
                if (open.count(inner)) {
                    error("", "", "Le type « " + inner + " » se contient lui-même, par le champ « " + f.name + " »" +
                                      (inner == name ? "" : " du type « " + name + " »") + " : un cluster ne peut pas être l'un de ses propres champs.");
                    f.type = Type::F64;
                    continue;
                }
                place(inner);
            }
            // Une classe après sa base et ses interfaces (0.44) : la déclaration C++ de la classe dérivée les nomme. Une boucle
            // d'héritage est signalée plus loin.
            std::vector<std::string> parents = info.interfaces;
            if (!info.base.empty()) parents.insert(parents.begin(), info.base);
            for (const std::string& parent : parents)
                if (infos.count(parent) && !open.count(parent)) place(parent);
            open.erase(name);
            done.insert(name);
            result_.types.push_back(info);
        };
        for (const TypeDef& t : project_.types)
            if (infos.count(t.name)) place(t.name);
        checkHierarchy();
        // La valeur initiale d'un champ qui est une énumération (0.39) : l'identifiant de l'une de ses valeurs, que
        // le générateur lira par son nom C++.
        for (TypeInfo& info : result_.types)
            for (FieldInfo& f : info.fields)
                if (f.type.base == Base::Enum)
                    f.def = enumDefault(f.type, f.def, "La valeur initiale du champ « " + f.name + " » du type « " + info.name + " »", "", "");
        for (std::size_t k = before; k < result_.diagnostics.size(); ++k) result_.typesOk = result_.typesOk && result_.diagnostics[k].severity != "error";
    }

    // L'héritage des classes (0.44). Une base qui existe, qui est une classe et non une interface, sans boucle ; des
    // interfaces qui existent et en sont, chacune une fois. Une interface n'a ni attribut, ni base, ni interface à elle.
    // Puis, pour chaque classe : ses ancêtres, de sa base à la racine ; les interfaces qu'elle implémente, les siennes puis
    // celles de ses ancêtres. Un attribut ne porte pas le nom d'un attribut hérité, qu'il masquerait ; son nom C++ n'est
    // pas celui d'un attribut hérité non plus. result_.types range déjà chaque classe après sa base.
    void checkHierarchy()
    {
        for (TypeInfo& info : result_.types) {
            if (!info.isClass) continue;
            const std::string what = std::string(info.isInterface ? "L'interface « " : "La classe « ") + info.name + " »";
            if (info.isInterface) {
                if (!info.fields.empty())
                    error("", "", what + " a des attributs : une interface n'en a pas, elle ne dit que des méthodes. Retirez-les, ou faites-en une classe.");
                if (!info.base.empty())
                    error("", "", what + " hérite de « " + info.base + " » : une interface n'hérite d'aucune classe. Retirez sa classe de base.");
                if (!info.interfaces.empty())
                    error("", "", what + " implémente d'autres interfaces : une interface ne le peut pas encore. Retirez-les.");
                // Finale, à instance unique (0.47) : une interface n'est ni l'une ni l'autre, elle est faite pour être implémentée.
                if (info.isFinal || info.isSingleton)
                    error("", "", what + " est cochée « " + (info.isFinal ? "Finale" : "Instance unique") +
                                      " » : une interface ne s'instancie pas, des classes l'implémentent. Décochez-la.");
                info.base.clear();
                info.interfaces.clear();
                info.isFinal = false;
                info.isSingleton = false;
            }
            if (!info.base.empty()) {
                const TypeInfo* b = result_.findType(info.base);
                std::string why;
                if (!b) why = "que le projet n'a pas. Choisissez-en une autre dans la page des types.";
                else if (!b->isClass) why = "qui n'est pas une classe : une classe n'hérite que d'une classe.";
                else if (b->isInterface) why = "qui est une interface : mettez-la parmi ses interfaces, une classe n'hérite que d'une classe.";
                else if (b->name == info.name) why = "c'est-à-dire d'elle-même.";
                // Depuis la 0.47 : d'une classe finale, ou à instance unique, rien ne dérive.
                else if (b->isFinal) why = "qui est finale : aucune classe n'en dérive. Décochez « Finale » sur sa carte, ou choisissez une autre base.";
                else if (b->isSingleton)
                    why = "qui est à instance unique : son objet est le seul de sa classe, aucune classe n'en dérive. Choisissez une autre base.";
                if (!why.empty()) {
                    error("", "", what + " hérite de « " + info.base + " », " + why);
                    info.base.clear();
                }
            }
            std::vector<std::string> kept;
            for (const std::string& name : info.interfaces) {
                const TypeInfo* i = result_.findType(name);
                if (!i || !i->isClass || !i->isInterface)
                    error("", "", what + " implémente « " + name + " », " +
                                      (!i ? std::string("que le projet n'a pas.") : "qui n'est pas une interface : une classe hérite d'une classe par sa classe de base.") +
                                      " Retirez-la de ses interfaces.");
                else if (std::find(kept.begin(), kept.end(), name) != kept.end())
                    error("", "", what + " implémente deux fois l'interface « " + name + " ».");
                else kept.push_back(name);
            }
            info.interfaces = kept;
        }
        // Les ancêtres, en remontant les bases. Une boucle est dite une fois, et les classes qui la forment perdent leur base.
        for (TypeInfo& info : result_.types) {
            if (!info.isClass) continue;
            std::vector<std::string> chain;
            for (std::string at = info.base; !at.empty();) {
                const auto again = std::find(chain.begin(), chain.end(), at);
                if (at == info.name || again != chain.end()) {
                    std::vector<std::string> loop(at == info.name ? chain.begin() : again, chain.end());
                    if (at == info.name) loop.insert(loop.begin(), info.name);
                    std::vector<std::string> quoted;
                    for (const std::string& name : loop) quoted.push_back("« " + name + " »");
                    error("", "", "Les classes " + join(quoted, ", ") + " héritent les unes des autres en boucle : une classe ne peut pas être l'un de ses propres ancêtres. "
                                  "Changez l'une de ces classes de base.");
                    for (TypeInfo& other : result_.types)
                        if (std::find(loop.begin(), loop.end(), other.name) != loop.end()) other.base.clear();
                    // On recommence, la boucle défaite : une classe qui n'en fait pas partie garde sa base.
                    chain.clear();
                    at = info.base;
                    continue;
                }
                chain.push_back(at);
                const TypeInfo* b = result_.findType(at);
                at = b ? b->base : std::string();
            }
            info.ancestors = chain;
        }
        for (TypeInfo& info : result_.types) {
            if (!info.isClass) continue;
            // Une interface que sa base implémente déjà (0.45) : le C++ la verrait deux fois parmi ses bases, et ne saurait
            // laquelle prendre pour y convertir un objet. La classe l'implémente déjà par sa base.
            std::vector<std::string> own;
            for (const std::string& i : info.interfaces) {
                std::string by;
                for (const std::string& name : info.ancestors)
                    if (const TypeInfo* b = result_.findType(name); b && by.empty() && std::find(b->interfaces.begin(), b->interfaces.end(), i) != b->interfaces.end())
                        by = b->name;
                if (by.empty()) own.push_back(i);
                else error("", "", "La classe « " + info.name + " » implémente « " + i + " », que sa classe de base « " + by +
                                       " » implémente déjà : elle l'implémente par elle. Retirez-la de ses interfaces.");
            }
            info.interfaces = own;
            std::vector<std::string> all = info.interfaces;
            for (const std::string& name : info.ancestors)
                if (const TypeInfo* b = result_.findType(name))
                    for (const std::string& i : b->interfaces)
                        if (std::find(all.begin(), all.end(), i) == all.end()) all.push_back(i);
            info.allInterfaces = all;
            // Les attributs hérités : aucun des siens ne porte leur nom ; son nom C++ est pris ailleurs s'il le faut.
            std::map<std::string, std::string> inherited;   // nom -> classe
            std::set<std::string> idents;
            for (const std::string& name : info.ancestors) {
                const TypeInfo* b = result_.findType(name);
                if (!b) continue;
                for (const FieldInfo& f : b->fields) {
                    inherited.insert({f.name, b->name});
                    idents.insert(f.ident);
                }
            }
            for (FieldInfo& f : info.fields) {
                if (const auto it = inherited.find(f.name); it != inherited.end())
                    error("", "", "L'attribut « " + f.name + " » de la classe « " + info.name + " » porte le nom d'un attribut de « " + it->second +
                                      " », dont elle hérite : il le masquerait. Renommez l'un des deux.");
                const std::string base = f.ident;
                for (int k = 2; idents.count(f.ident); ++k) f.ident = base + std::to_string(k);
            }
        }
    }

    // Le type qu'écrit ce texte. parseType ne connaît pas le projet : un nom de type y est un cluster. S'il est
    // celui d'une énumération du projet (0.39), le type en devient une : la valeur, un tableau de ses valeurs, les
    // éléments d'une file d'attente ou d'un notificateur.
    Type typeOf(const std::string& text) const
    {
        Type t = parseType(text);
        if (!isNamed(t)) return t;
        const TypeDef* def = project_.findType(typeTagName(t.tag));
        if (!def || (!def->isEnum() && !def->isClass())) return t;
        // Une classe (0.41) : son nom désigne un objet, une référence ; un tableau ou une file d'objets ne sont pas concrets.
        const Base named = def->isEnum() ? Base::Enum : Base::Object;
        if (t.base == Base::Cluster) t.base = named;
        if (t.item == Base::Cluster) t.item = named;
        return t;
    }

    // Les classes du projet (0.41) : leurs membres, des VI du projet sous la clé « Classe:membre », chacun avec le nom
    // C++ de sa fonction membre. Une classe a au plus un destructeur ; depuis la 0.45, plusieurs constructeurs, aux
    // entrées différentes. Aucun membre n'est le VI principal, ni ne s'appelle comme un sous-VI.
    //
    // La surcharge (0.45) : les méthodes de même nom de fonction partagent leur nom C++. Une méthode qui porte le nom de
    // fichier d'une méthode d'un ancêtre la redéfinit, et prend le sien ; une surcharge d'une fonction qu'elle hérite,
    // publique ou protégée, aussi : le C++ les voit ensemble, avec un « using » (findUsings).
    void buildClasses()
    {
        for (TypeInfo& info : result_.types) {
            if (!info.isClass) continue;
            // Les noms C++ déjà pris dans la classe : le sien, ceux de ses attributs, et ceux que le code généré emploie
            // sans les qualifier, qu'une fonction membre masquerait ; depuis la 0.44, ceux de ses ancêtres et de ses
            // interfaces, rangés avant elle.
            std::set<std::string> taken{info.ident, "fl_construire", "fl_detruire", "fl_fermer", "fl_name", "flrt", "flt", "flg", "std", "main",
                                        "to_string", "from_value", "use", "self"};
            for (const FieldInfo& f : info.fields) taken.insert(f.ident);
            std::vector<std::string> parents = info.ancestors;
            parents.insert(parents.end(), info.allInterfaces.begin(), info.allInterfaces.end());
            for (const std::string& parent : parents)
                if (const auto it = classIdents_.find(parent); it != classIdents_.end()) taken.insert(it->second.begin(), it->second.end());
            std::map<std::string, std::string> fnIdents;   // nom de fonction -> nom C++ (0.45)
            std::vector<std::string> fresh;                // les méthodes qui ne redéfinissent rien, nommées ensuite
            for (const auto& kv : project_.vis) {
                const Vi& vi = kv.second;
                if (vi.cls != info.name) continue;
                info.members.push_back(kv.first);
                std::string ident;
                // Une interface (0.44) n'a que des méthodes, publiques : elle n'en dit que les entrées et les sorties.
                if (info.isInterface && vi.role != kRoleMethod)
                    error(kv.first, "", "Une interface n'a ni constructeur ni destructeur : elle ne s'instancie pas. Supprimez ce membre, ou faites de « " +
                                            info.name + " » une classe.");
                else if (info.isInterface && (vi.isPrivate || vi.isProtected))
                    error(kv.first, "", "Les méthodes d'une interface sont publiques : c'est ce qu'elle promet aux autres. Rendez « " + vi.member + " » publique.");
                // Une méthode qui porte le nom d'une méthode d'un ancêtre ou d'une interface (0.44) la redéfinit : elle prend son
                // nom C++. checkOverrides vérifie que celle-ci est virtuelle, et que les entrées et les sorties sont les mêmes.
                std::string redefined;
                if (vi.role == kRoleMethod)
                    for (const std::string& parent : parents) {
                        const auto pm = project_.vis.find(memberKey(parent, vi.member));
                        if (pm != project_.vis.end() && pm->second.role == kRoleMethod && memberIdents_.count(pm->first)) {
                            redefined = pm->first;
                            break;
                        }
                    }
                // Une méthode de classe (0.47) ne redéfinit rien, et rien ne la redéfinit : elle n'est pas virtuelle.
                if (!redefined.empty() && (vi.isStatic || project_.vis.at(redefined).isStatic)) {
                    const Vi& theirs = project_.vis.at(redefined);
                    error(kv.first, "", vi.isStatic ? "« " + vi.member + " » est une méthode de classe : elle ne redéfinit pas la méthode de même nom de « " +
                                                          theirs.cls + " », elle la masquerait. Renommez l'une des deux."
                                                    : "« " + vi.member + " » porte le nom d'une méthode de classe de « " + theirs.cls +
                                                          " » : elle la masquerait. Renommez l'une des deux.");
                    redefined.clear();
                }
                if (!redefined.empty()) {
                    info.overrides[vi.member] = redefined;
                    ident = memberIdents_[redefined].second;
                    fnIdents.emplace(vi.function(), ident);
                } else if (vi.role == kRoleConstructor) {
                    // Plusieurs constructeurs (0.45) : « Instancier » choisit le sien, le premier par défaut.
                    info.constructors.push_back(kv.first);
                    if (info.constructor.empty()) info.constructor = kv.first;
                    ident = "fl_construire";
                } else if (vi.role == kRoleDestructor) {
                    if (!info.destructor.empty())
                        error(kv.first, "", "La classe « " + info.name + " » a déjà un destructeur : « " + project_.vis.at(info.destructor).member +
                                                " ». Elle n'en a qu'un.");
                    else info.destructor = kv.first;
                    ident = "fl_detruire";
                } else {
                    fresh.push_back(kv.first);
                    continue;
                }
                memberIdents_[kv.first] = {info.ident, ident};
            }
            for (const std::string& key : fresh) {
                const Vi& vi = project_.vis.at(key);
                const std::string fn = vi.function();
                std::string ident;
                if (const auto it = fnIdents.find(fn); it != fnIdents.end()) {
                    ident = it->second;   // une autre surcharge de la classe
                } else if (const std::string inherited = inheritedIdent(parents, fn); !inherited.empty()) {
                    ident = inherited;    // une surcharge d'une fonction qu'elle hérite
                } else if (vi.isOperator()) {
                    ident = "operator" + vi.op;   // un opérateur (0.46) : « operator+ », qui ne se confond avec aucun nom
                } else {
                    std::string base = cppIdent(fn, "methode");
                    if (startsWith(base, "vi_") || startsWith(base, "cls_") || startsWith(base, "fl_")) base = "m_" + base;
                    ident = base;
                    for (int k = 2; !taken.insert(ident).second; ++k) ident = base + "_" + std::to_string(k);
                }
                fnIdents[fn] = ident;
                memberIdents_[key] = {info.ident, ident};
            }
            classIdents_[info.name] = taken;
            for (const std::string& key : info.members) classIdents_[info.name].insert(memberIdents_[key].second);
            findAccessors(info);
        }
        findAbstract();
        for (const auto& kv : project_.vis) {
            if (!kv.second.isMember()) continue;
            const TypeInfo* t = result_.findType(kv.second.cls);
            if (!t || !t->isClass) error(kv.first, "", "La classe « " + kv.second.cls + " » de ce membre a une erreur : voyez la page des types.");
        }
        if (const auto main = project_.vis.find(project_.mainVi); main != project_.vis.end() && main->second.isMember())
            error("", "", "Le VI principal ne peut pas être un membre de classe (« " + main->second.member + " » de « " + main->second.cls +
                              " ») : choisissez un VI.");
    }

    // Le nom C++ d'une fonction que la classe hérite (0.45) : celui d'une méthode publique ou protégée de ce nom de fonction,
    // dans la classe parente la plus proche qui en a une ; vide s'il n'y en a pas.
    std::string inheritedIdent(const std::vector<std::string>& parents, const std::string& fn) const
    {
        for (const std::string& parent : parents)
            for (const auto& kv : project_.vis) {
                const Vi& m = kv.second;
                if (m.cls != parent || m.role != kRoleMethod || m.isPrivate || m.function() != fn) continue;
                if (const auto it = memberIdents_.find(kv.first); it != memberIdents_.end()) return it->second.second;
            }
        return std::string();
    }

    // Les classes abstraites (0.44) : une interface ; une classe dont une méthode virtuelle pure, la sienne, celle d'un
    // ancêtre ou d'une interface qu'elle implémente, n'est redéfinie par aucune méthode qui ait du code, dans elle ou dans
    // un ancêtre placé en dessous de celui qui la déclare (et qui implémente l'interface, pour une interface).
    void findAbstract()
    {
        for (TypeInfo& t : result_.types) {
            if (!t.isClass) continue;
            if (t.isInterface) {
                t.isAbstract = true;
                continue;
            }
            std::vector<std::string> chain{t.name};
            chain.insert(chain.end(), t.ancestors.begin(), t.ancestors.end());
            std::vector<std::pair<std::string, std::string>> slots;   // (classe ou interface, méthode)
            for (const std::string& c : chain)
                for (const auto& kv : project_.vis)
                    if (kv.second.cls == c && kv.second.role == kRoleMethod && kv.second.isPure) slots.push_back({c, kv.second.member});
            for (const std::string& i : t.allInterfaces)
                for (const auto& kv : project_.vis)
                    if (kv.second.cls == i && kv.second.role == kRoleMethod) slots.push_back({i, kv.second.member});
            std::set<std::string> named;
            for (const auto& slot : slots) {
                const TypeInfo* s = result_.findType(slot.first);
                const bool viaInterface = s && s->isInterface;
                bool done = false;
                for (const std::string& z : chain) {
                    if (z == slot.first || (viaInterface && !result_.derives(z, slot.first))) break;
                    const auto it = project_.vis.find(memberKey(z, slot.second));
                    if (it != project_.vis.end() && it->second.role == kRoleMethod) {
                        done = !it->second.isPure;
                        break;
                    }
                }
                if (!done && named.insert(slot.second).second) t.missing.push_back(memberKey(slot.first, slot.second));
            }
            t.isAbstract = !t.missing.empty();
        }
    }

    // Une méthode sans code (0.44) : virtuelle pure, ou méthode d'une interface. Rien ne se compile pour elle.
    bool isPureMember(const std::string& key) const
    {
        const auto it = project_.vis.find(key);
        if (it == project_.vis.end() || it->second.role != kRoleMethod) return false;
        if (it->second.isPure) return true;
        const TypeInfo* t = result_.findType(it->second.cls);
        return t && t->isInterface;
    }

    // Une méthode est-elle virtuelle (0.44) : cochée « Virtuelle » ou « Virtuelle pure », méthode d'une interface, ou
    // redéfinition d'une méthode virtuelle.
    bool isVirtualMember(const std::string& key) const
    {
        const auto it = project_.vis.find(key);
        if (it == project_.vis.end() || it->second.role != kRoleMethod) return false;
        if (it->second.isVirtual || it->second.isPure) return true;
        const TypeInfo* t = result_.findType(it->second.cls);
        if (!t) return false;
        if (t->isInterface) return true;
        const auto over = t->overrides.find(it->second.member);
        return over != t->overrides.end() && over->second != key && isVirtualMember(over->second);
    }

    // Les redéfinitions (0.44), une fois les interfaces de toutes les méthodes connues. Une méthode qui porte le nom d'une
    // méthode héritée doit la redéfinir : celle-ci est virtuelle, et les deux ont les mêmes entrées et les mêmes sorties,
    // du même type, dans le même ordre, sous la même forme. Une méthode virtuelle n'est pas un modèle variadique.
    void checkOverrides()
    {
        const auto shape = [](const ViInterface& i) {
            std::string s = i.form + "|";
            for (const Terminal& t : i.inputs) s += (t.inout ? "&" : "") + typeId(t.type) + (t.repeats ? "*" : "") + ",";
            s += "|";
            for (const Terminal& t : i.outputs)
                if (!t.inout) s += typeId(t.type) + (t.repeats ? "*" : "") + ",";
            return s;
        };
        for (const TypeInfo& t : result_.types) {
            if (!t.isClass) continue;
            for (const std::string& key : t.members) {
                const Vi& vi = project_.vis.at(key);
                if (vi.role != kRoleMethod) continue;
                const ViInterface& mine = result_.vis[key].iface;
                if (isVirtualMember(key) && mine.form == "template")
                    error(key, "", "Une méthode virtuelle ne peut pas être un modèle variadique (forme « modèle » de son entrée ou de sa sortie répétable) : "
                                   "choisissez des tableaux, ou la liste variable du C, dans ses propriétés.");
                const auto over = t.overrides.find(vi.member);
                if (over == t.overrides.end()) continue;
                const Vi& nearest = project_.vis.at(over->second);
                if (nearest.function() != vi.function()) {
                    error(key, "", "« " + vi.member + " » redéfinit la méthode de même nom de « " + nearest.cls + " », une surcharge de « " +
                                       nearest.function() + " » : elle doit l'être aussi. Recréez-la par « Redéfinir », ou renommez-la.");
                    continue;
                }
                if (!isVirtualMember(over->second)) {
                    error(key, "", "« " + vi.member + " » porte le nom d'une méthode de « " + nearest.cls +
                                       " » qui n'est pas virtuelle : elle la masquerait. Cochez « Virtuelle » pour celle de « " + nearest.cls +
                                       " », ou renommez celle-ci.");
                    continue;
                }
                std::vector<std::string> parents = t.ancestors;
                parents.insert(parents.end(), t.allInterfaces.begin(), t.allInterfaces.end());
                for (const std::string& parent : parents) {
                    const std::string theirs = memberKey(parent, vi.member);
                    const auto pm = project_.vis.find(theirs);
                    if (pm == project_.vis.end() || pm->second.role != kRoleMethod || !isVirtualMember(theirs)) continue;
                    if (result_.hasErrors(theirs)) {
                        error(key, "", "« " + vi.member + " » redéfinit la méthode de même nom de « " + parent + " », qui a une erreur : corrigez-la d'abord.");
                        break;
                    }
                    if (shape(result_.vis[theirs].iface) != shape(mine)) {
                        error(key, "", "« " + vi.member + " » redéfinit la méthode de même nom de « " + parent +
                                           " » : elle doit avoir les mêmes entrées et les mêmes sorties, du même type et dans le même ordre (" +
                                           signatureText(result_.vis[theirs].iface) + ").");
                        break;
                    }
                    // Une méthode constante (0.47) se redéfinit constante, une autre non : le C++ y verrait deux méthodes.
                    if (pm->second.isConst != vi.isConst) {
                        error(key, "", "« " + vi.member + " » redéfinit la méthode de même nom de « " + parent + " », qui " +
                                           (pm->second.isConst ? "est constante : elle doit l'être aussi." : "n'est pas constante : elle ne doit pas l'être non plus.") +
                                           " Réglez sa sorte sur la carte de la classe.");
                        break;
                    }
                }
            }
        }
    }

    // La surcharge (0.45). Deux surcharges d'une fonction diffèrent par leurs entrées, dans l'ordre (une entrée et sortie
    // compte comme une entrée, une entrée répétable comme un tableau), et par leurs paramètres C++, sorties comprises, aux
    // références près : le C++ choisit d'après le type exact des arguments, il hésiterait sinon. Une fonction surchargée ne
    // prend ni la liste variable du C, ni le modèle variadique, pour son entrée ou sa sortie répétable.
    static std::string inputKey(const ViInterface& i)
    {
        std::string s;
        for (const Terminal& t : i.inputs) s += typeId(t.type) + ",";
        return s;
    }
    static std::string paramKey(const ViInterface& i)
    {
        std::string s = inputKey(i);   // puis les sorties : des paramètres comme les autres, à leur suite
        for (const Terminal& t : i.outputs)
            if (!t.inout) s += typeId(t.type) + ",";
        return s;
    }

    // Les surcharges keys d'une fonction, ses VI (fn), les constructeurs d'une classe (fn vide), les méthodes d'une classe,
    // les siennes (own) et celles qu'elle hérite : une erreur sur chacune des siennes qui ressemble trop à une autre.
    void checkOverloadSet(const std::vector<std::string>& keys, const std::string& fn, const std::set<std::string>& own)
    {
        const auto label = [&](const std::string& key) {
            const Vi& vi = project_.vis.at(key);
            return vi.isMember() ? vi.member : vi.name;
        };
        const auto what = [&](const std::string& key) {
            const Vi& vi = project_.vis.at(key);
            if (vi.role == kRoleConstructor) return "Un autre constructeur de « " + vi.cls + " »";
            return "Une autre surcharge de « " + (fn.empty() ? vi.function() : fn) + " »";
        };
        for (const std::string& key : keys) {
            if (!own.count(key) || broken_.count(key)) continue;
            const ViInterface& mine = result_.vis[key].iface;
            if (mine.form == "c" || mine.form == "template") {
                error(key, "", "Une fonction surchargée ne prend ni la liste variable du C, ni le modèle variadique : choisissez les tableaux "
                               "pour son entrée ou sa sortie répétable, dans les propriétés de la variable.");
                continue;
            }
            for (const std::string& other : keys) {
                if (other == key || broken_.count(other)) continue;
                const ViInterface& theirs = result_.vis[other].iface;
                if (inputKey(theirs) == inputKey(mine)) {
                    std::vector<std::string> names;
                    for (const Terminal& t : mine.inputs) names.push_back(t.name + " (" + typeLabel(t.type) + ")");
                    error(key, "", what(key) + " a les mêmes entrées, des mêmes types dans le même ordre (" +
                                       (names.empty() ? std::string("aucune") : join(names, ", ")) + ") : « " + label(other) +
                                       " ». Le C++ ne saurait pas laquelle exécuter : changez le type ou le nombre des entrées de l'une des deux.");
                    break;
                }
                if (paramKey(theirs) == paramKey(mine)) {
                    error(key, "", what(key) + " a, en C++, les mêmes paramètres, entrées et sorties des mêmes types dans le même ordre : « " +
                                       label(other) + " ». Le C++ ne saurait pas laquelle exécuter : changez le type d'une entrée de l'une des deux.");
                    break;
                }
            }
        }
    }

    // Les surcharges du projet (0.45) : celles des VI, par nom de fonction ; les constructeurs de chaque classe ; ses
    // méthodes de même nom de fonction, les siennes et celles dont elle hérite, publiques ou protégées, une redéfinition
    // prenant la place de ce qu'elle redéfinit. Chacun connaît ensuite les clés de ses surcharges.
    std::set<std::string> broken_;   // les VI qui avaient une erreur avant cette vérification : on ne les compare pas

    void checkOverloads()
    {
        for (const auto& kv : project_.vis)
            if (result_.hasErrors(kv.first)) broken_.insert(kv.first);
        std::map<std::string, std::vector<std::string>> groups;
        for (const auto& kv : project_.vis)
            if (!kv.second.isMember()) groups[kv.second.function()].push_back(kv.first);
        for (const auto& g : groups)
            if (g.second.size() > 1) checkOverloadSet(g.second, g.first, std::set<std::string>(g.second.begin(), g.second.end()));
        for (TypeInfo& t : result_.types) {
            if (!t.isClass) continue;
            if (t.constructors.size() > 1) {
                checkOverloadSet(t.constructors, std::string(), std::set<std::string>(t.constructors.begin(), t.constructors.end()));
                for (const std::string& key : t.constructors) result_.vis[key].iface.overloads = t.constructors;
            }
            std::vector<std::string> order{t.name};
            order.insert(order.end(), t.ancestors.begin(), t.ancestors.end());
            order.insert(order.end(), t.allInterfaces.begin(), t.allInterfaces.end());
            std::map<std::string, std::vector<std::string>> byFn;
            std::set<std::string> stems, own;
            for (const std::string& c : order) {
                const TypeInfo* ct = result_.findType(c);
                if (!ct) continue;
                for (const std::string& key : ct->members) {
                    const Vi& m = project_.vis.at(key);
                    if (m.role != kRoleMethod || (c != t.name && m.isPrivate) || !stems.insert(m.member).second) continue;
                    byFn[m.function()].push_back(key);
                    if (c == t.name) own.insert(key);
                }
            }
            for (const auto& g : byFn) {
                if (g.second.size() < 2) continue;
                checkOverloadSet(g.second, g.first, own);
                for (const std::string& key : g.second)
                    if (own.count(key)) result_.vis[key].iface.overloads = g.second;
            }
        }
    }

    // Ce que le C++ trouve sous le nom C++ ident dans la classe cls (0.45), par paramètres (paramKey) : les fonctions membres
    // qu'elle déclare, et celles qu'y rendent visibles ses « using » ; sans l'un ni l'autre, celles de ses classes parentes.
    struct Slot {
        std::string key;
        bool isPrivate = false;
        bool isProtected = false;
    };
    using Slots = std::map<std::string, Slot>;
    std::map<std::pair<std::string, std::string>, Slots> slots_;

    static std::vector<std::string> directParents(const TypeInfo& t)
    {
        std::vector<std::string> out;
        if (!t.base.empty()) out.push_back(t.base);
        out.insert(out.end(), t.interfaces.begin(), t.interfaces.end());
        return out;
    }

    const Slots& visibleSlots(const std::string& cls, const std::string& ident)
    {
        const auto at = std::make_pair(cls, ident);
        if (const auto it = slots_.find(at); it != slots_.end()) return it->second;
        Slots found;
        const TypeInfo* t = result_.findType(cls);
        if (t && t->isClass) {
            bool declares = false;
            for (const std::string& key : t->members) {
                const Vi& m = project_.vis.at(key);
                const auto id = memberIdents_.find(key);
                // Un membre qui a une erreur n'est pas déclaré dans sa classe (codegen) : le C++ ne l'y trouve pas.
                if (m.role != kRoleMethod || id == memberIdents_.end() || id->second.second != ident || result_.hasErrors(key)) continue;
                declares = true;
                found.emplace(paramKey(result_.vis[key].iface), Slot{key, m.isPrivate, m.isProtected});
            }
            bool uses = false;
            for (const TypeInfo::Using& u : t->usings) {
                if (u.ident != ident) continue;
                uses = true;
                for (const auto& kv : visibleSlots(u.parent, ident)) found.emplace(kv.first, kv.second);
            }
            if (!declares && !uses)
                for (const std::string& parent : directParents(*t))
                    for (const auto& kv : visibleSlots(parent, ident)) found.emplace(kv.first, kv.second);
        }
        return slots_[at] = found;
    }

    // Les « using » des classes (0.45). En C++, une fonction membre masque toutes celles de même nom de ses classes
    // parentes : « using Parent::nom; » les rend visibles à côté des siennes. Il en faut un pour chaque classe parente dont
    // une fonction publique ou protégée de ce nom n'est pas redéfinie, et aussi quand plusieurs classes parentes en ont
    // sans que la classe en déclare : le C++ ne saurait pas dans laquelle chercher. Un « using » rend visibles toutes les
    // fonctions de ce nom de la classe parente : une privée parmi elles l'empêche, c'est une erreur. Les classes sont
    // rangées après leurs classes parentes : celles-ci ont déjà les leurs.
    void findUsings()
    {
        for (TypeInfo& t : result_.types) {
            if (!t.isClass) continue;
            const std::vector<std::string> parents = directParents(t);
            std::map<std::string, std::vector<std::string>> own;   // nom C++ -> ses méthodes
            for (const std::string& key : t.members)
                if (project_.vis.at(key).role == kRoleMethod && memberIdents_.count(key) && !result_.hasErrors(key))
                    own[memberIdents_.at(key).second].push_back(key);
            // Les noms à examiner : ceux de ses méthodes, ceux que plusieurs classes parentes ont en commun.
            std::set<std::string> idents, inherited;
            for (const auto& kv : own) idents.insert(kv.first);
            std::map<std::string, int> seen;
            for (const std::string& parent : parents) {
                const TypeInfo* p = result_.findType(parent);
                if (!p) continue;
                std::vector<std::string> chain{p->name};
                chain.insert(chain.end(), p->ancestors.begin(), p->ancestors.end());
                chain.insert(chain.end(), p->allInterfaces.begin(), p->allInterfaces.end());
                std::set<std::string> names;
                for (const std::string& c : chain)
                    if (const TypeInfo* ct = result_.findType(c))
                        for (const std::string& key : ct->members)
                            if (project_.vis.at(key).role == kRoleMethod && memberIdents_.count(key)) names.insert(memberIdents_.at(key).second);
                for (const std::string& name : names) {
                    inherited.insert(name);
                    if (++seen[name] == 2) idents.insert(name);
                }
            }
            for (const std::string& ident : idents) {
                const auto mine = own.find(ident);
                std::set<std::string> covered;
                if (mine != own.end())
                    for (const std::string& key : mine->second) covered.insert(paramKey(result_.vis[key].iface));
                std::vector<std::string> with;
                for (const std::string& parent : parents)
                    if (!visibleSlots(parent, ident).empty()) with.push_back(parent);
                if (mine == own.end() && with.size() < 2) continue;
                for (const std::string& parent : with) {
                    const Slots& theirs = visibleSlots(parent, ident);
                    bool needed = false, open = false;
                    std::string hidden;
                    for (const auto& kv : theirs) {
                        if (kv.second.isPrivate) {
                            if (hidden.empty()) hidden = kv.second.key;
                            continue;
                        }
                        if (!covered.count(kv.first)) needed = true;
                        if (!kv.second.isProtected) open = true;
                    }
                    if (!needed) continue;
                    if (!hidden.empty()) {
                        if (mine != own.end()) {
                            const Vi& m = project_.vis.at(mine->second.front());
                            const Vi& h = project_.vis.at(hidden);
                            error(mine->second.front(), "", "En C++, « " + m.function() + " » de « " + t.name + " » masquerait les surcharges de « " +
                                                                h.function() + " » que la classe hérite de « " + parent +
                                                                " » ; un « using » les rendrait visibles, mais « " + h.member + " » de « " + h.cls +
                                                                " » est privée. Rendez-la protégée, ou donnez un autre nom de fonction à cette méthode.");
                        }
                        continue;
                    }
                    t.usings.push_back({parent, ident, !open});
                    for (const auto& kv : theirs) covered.insert(kv.first);
                }
            }
            // Les noms sous lesquels elle voit plusieurs fonctions : leurs appels donnent des arguments du type exact.
            for (const auto& kv : own) inherited.insert(kv.first);
            for (const std::string& ident : inherited)
                if (visibleSlots(t.name, ident).size() > 1) t.overloadedIdents.insert(ident);
            if (const std::vector<std::string>* ctors = constructorsFor(t); ctors && ctors->size() > 1) t.overloadedIdents.insert("fl_construire");
        }
    }

    // Les entrées et les sorties d'une méthode, pour un message : « entrées : valeur (DBL) ; sorties : mesure (DBL) ».
    static std::string signatureText(const ViInterface& i)
    {
        const auto list = [](const std::vector<Terminal>& terms, bool outputs) {
            std::vector<std::string> parts;
            for (const Terminal& t : terms)
                if (!outputs || !t.inout) parts.push_back(t.name + " (" + typeLabel(t.type) + ")");
            return parts.empty() ? std::string("aucune") : join(parts, ", ");
        };
        return "entrées : " + list(i.inputs, false) + " ; sorties : " + list(i.outputs, true);
    }

    // La portée d'un membre ou d'un attribut (0.44), et s'il se nomme d'un VI de la classe « from » (vide hors de toute
    // classe), sur un objet de la classe « via » ; « owner » le déclare. Comme en C++ : public partout ; privé dans les
    // membres de sa classe ; protégé aussi dans ceux des classes qui en dérivent, sur un objet de leur propre classe ou
    // d'une classe qui en dérive.
    enum class Reach { Public, Protected, Private };
    static Reach accessOf(const Vi& m) { return m.isPrivate ? Reach::Private : m.isProtected ? Reach::Protected : Reach::Public; }
    static Reach accessOf(const FieldInfo& f) { return f.isPublic ? Reach::Public : f.isProtected ? Reach::Protected : Reach::Private; }
    bool reachable(const std::string& owner, Reach access, const std::string& from, const std::string& via) const
    {
        if (access == Reach::Public) return true;
        if (from.empty()) return false;
        if (from == owner) return true;
        if (access == Reach::Private) return false;
        return result_.derives(from, owner) && result_.derives(via, from);
    }

    // Le membre « name » d'un objet de la classe t (0.44) : le sien, sinon celui de l'ancêtre le plus proche qui en a un,
    // sinon celui d'une interface qu'elle implémente. Sa clé ; vide s'il n'y en a pas.
    std::string findMember(const TypeInfo& t, const std::string& name) const
    {
        if (name.empty()) return std::string();
        std::vector<std::string> order{t.name};
        order.insert(order.end(), t.ancestors.begin(), t.ancestors.end());
        order.insert(order.end(), t.allInterfaces.begin(), t.allInterfaces.end());
        for (const std::string& c : order)
            if (project_.vis.count(memberKey(c, name))) return memberKey(c, name);
        return std::string();
    }

    // Les constructeurs parmi lesquels « Instancier » choisit pour la classe t (0.44, 0.45) : les siens, sinon ceux de
    // l'ancêtre le plus proche qui en a ; nul s'il n'y en a aucun. Ceux de ses ancêtres seuls pour « Méthode parente ».
    const std::vector<std::string>* constructorsFor(const TypeInfo& t, bool ancestorsOnly = false) const
    {
        if (!ancestorsOnly && !t.constructors.empty()) return &t.constructors;
        for (const std::string& name : t.ancestors)
            if (const TypeInfo* b = result_.findType(name); b && !b->constructors.empty()) return &b->constructors;
        return nullptr;
    }

    // Celui que choisit le nœud n (0.45) : props.ctor, son nom de membre ; sans choix, le premier. Vide si son choix n'en
    // désigne aucun.
    std::string chosenConstructor(const std::vector<std::string>* ctors, const Node* n) const
    {
        if (!ctors || ctors->empty()) return std::string();
        const std::string asked = n ? n->props[kPropCtor].asString() : std::string();
        if (asked.empty()) return ctors->front();
        for (const std::string& key : *ctors) {
            std::string cls, member;
            if (splitMemberKey(key, cls, member) && member == asked) return key;
        }
        return std::string();
    }

    // Une entrée, ou une entrée et sortie, parmi les variables d'un VI : sans attendre son interface.
    static bool hasInputs(const Vi& vi)
    {
        for (const Variable& v : vi.variables)
            if (v.scope == "in" || v.scope == kScopeInOut) return true;
        return false;
    }

    // Le constructeur de la classe de base qu'un constructeur exécute de lui-même, sans « Méthode parente » (0.44) : depuis la
    // 0.45, le premier de l'ancêtre le plus proche qui n'a pas d'entrée, sinon son premier (checkMemberInheritance dit
    // alors qu'il faut « Méthode parente »). Vide s'il n'y en a aucun.
    std::string implicitBaseConstructor(const Vi& vi) const
    {
        const TypeInfo* t = vi.isMember() ? result_.findType(vi.cls) : nullptr;
        const std::vector<std::string>* ctors = t && t->isClass ? constructorsFor(*t, true) : nullptr;
        if (!ctors) return std::string();
        for (const std::string& key : *ctors)
            if (!hasInputs(project_.vis.at(key))) return key;
        return ctors->front();
    }

    // Les méthodes qui redéfinissent celle de clé key dans les classes qui en dérivent (0.44) : un appel par un objet de
    // sa classe peut les exécuter à sa place.
    std::vector<std::string> overridersOf(const std::string& key) const
    {
        std::vector<std::string> out;
        std::string cls, member;
        if (!splitMemberKey(key, cls, member)) return out;
        for (const TypeInfo& x : result_.types) {
            if (!x.isClass || x.name == cls || !result_.derives(x.name, cls)) continue;
            const auto it = project_.vis.find(memberKey(x.name, member));
            if (it != project_.vis.end() && it->second.role == kRoleMethod) out.push_back(it->first);
        }
        return out;
    }

    // Le membre que le nœud « Méthode parente » n exécute dans le membre vi (0.44) : pour un constructeur, celui de
    // l'ancêtre le plus proche qui en a, que le nœud choisit (0.45) ; pour une méthode, celle de même nom de l'ancêtre le
    // plus proche qui en a une. Vide sinon.
    std::string parentMember(const Vi& vi, const Node* n) const
    {
        const TypeInfo* t = vi.isMember() ? result_.findType(vi.cls) : nullptr;
        if (!t || !t->isClass) return std::string();
        if (vi.role == kRoleConstructor) return chosenConstructor(constructorsFor(*t, true), n);
        for (const std::string& name : t->ancestors)
            if (vi.role == kRoleMethod && project_.vis.count(memberKey(name, vi.member))) return memberKey(name, vi.member);
        return std::string();
    }

    // Ce qu'un objet de la classe t demande au programme (0.44), sans qu'un nœud le nomme : pour elle et pour chacun de ses
    // ancêtres, le destructeur, que fl_fermer enchaîne, et les méthodes virtuelles qui ont du code, que leur table des
    // fonctions virtuelles désigne.
    std::vector<std::string> classNeeds(const TypeInfo& t) const
    {
        std::vector<std::string> out;
        std::vector<std::string> chain{t.name};
        chain.insert(chain.end(), t.ancestors.begin(), t.ancestors.end());
        for (const std::string& name : chain) {
            const TypeInfo* c = result_.findType(name);
            if (!c) continue;
            for (const std::string& key : c->members) {
                const Vi& m = project_.vis.at(key);
                if (m.role == kRoleDestructor || (m.role == kRoleMethod && !isPureMember(key) && isVirtualMember(key))) out.push_back(key);
            }
        }
        return out;
    }

    // Les accesseurs des attributs d'une classe (0.42), reconnus à leur nom et à leur forme (findFieldAccessors, dans
    // model.cpp, que le workspace emploie aussi pour les faire suivre leur attribut, 0.43). Le type de la broche se
    // vérifie là où le nœud « Propriétés » s'en sert : une sortie automatique n'a le sien qu'après l'analyse de la méthode.
    void findAccessors(TypeInfo& info)
    {
        for (FieldInfo& f : info.fields) {
            if (f.isStatic) continue;   // un attribut ou une constante de classe (0.47) : « Propriétés » de la classe, sans accesseur
            const FieldAccessors a = findFieldAccessors(project_, info.name, f.name, f.type == Type::Bool, typeId(f.type));
            f.getter = a.getter;
            f.setter = a.setter;
        }
    }

    // Les membres de classe (0.41) dont un nœud a besoin, posé dans le VI de clé « from » : la méthode que « Méthode »
    // exécute, et depuis la 0.44 ses redéfinitions, qu'il peut exécuter à sa place ; le constructeur qu'« Instancier »
    // exécute, le sien ou celui d'un ancêtre (0.44), et son destructeur, l'objet pouvant être détruit sans « Détruire » ; le
    // destructeur de « Détruire » ; les accesseurs dont « Propriétés » se sert (0.42), sauf dans un membre de la classe qui
    // déclare l'attribut ; le membre de la base qu'exécute « Méthode parente » (0.44).
    std::vector<std::string> memberCallees(const Node& n, const std::string& from) const
    {
        std::vector<std::string> out;
        const auto add = [&](const std::string& key) {
            if (!key.empty() && project_.vis.count(key) && std::find(out.begin(), out.end(), key) == out.end()) out.push_back(key);
        };
        const auto vit = project_.vis.find(from);
        const std::string owner = vit == project_.vis.end() ? std::string() : vit->second.cls;
        if (n.type == kNodeParent) {
            if (vit != project_.vis.end()) add(parentMember(vit->second, &n));
            return out;
        }
        const std::string cls = n.props["type"].asString();
        const TypeInfo* t = isTypeName(cls) ? result_.findType(cls) : nullptr;
        if (!t || !t->isClass) return out;
        if (n.type == kNodeObjProp) {
            for (const Json& item : n.props["items"].items()) {
                const std::string s = item.asString();
                const bool write = !s.empty() && s[0] == '=';
                const FieldInfo* f = result_.classField(*t, write ? s.substr(1) : s);
                if (!f || owner == f->owner) continue;
                const std::string& via = write ? f->setter : f->getter;
                if (!via.empty()) add(memberKey(f->owner, via));
            }
            return out;
        }
        if (n.type == kNodeInvoke) {
            const std::string key = findMember(*t, n.props["method"].asString());
            add(key);
            for (const std::string& other : overridersOf(key)) add(other);
            return out;
        }
        if (n.type == kNodeNew) add(chosenConstructor(constructorsFor(*t), &n));
        if (n.type == kNodeNew || n.type == kNodeDelete) add(t->destructor);
        return out;
    }

    // La valeur initiale d'un nombre de l'un des types de la 0.39, ou d'un tableau de ces nombres : elle doit être
    // celle d'un nombre de ce type (300 ne tient pas dans un octet). Les valeurs d'un i32 et d'un f64, elles, sont
    // prises comme avant : un fichier d'une version antérieure garde le sens qu'il avait.
    void checkNumberDefault(Type t, const Json& v, const std::string& what, const std::string& vi)
    {
        if (!isLateNumberBase(t.base) || v.isNull()) return;
        if (t.rank > 0) {
            if (!v.isArray()) return;
            for (const Json& e : v.items()) checkNumberDefault(t.element(), e, what, vi);
            return;
        }
        if (!isValueOf(t, v)) error(vi, "", what + " (" + v.dumpInline() + ") n'est pas celle d'un " + typeLabel(t) + ".");
    }

    // Ce qui empêche un type de dictionnaire déclaré d'en être un (0.56), en quelques mots ; vide s'il en est un, ou si ce
    // n'est pas un dictionnaire.
    static std::string dictTypeFault(Type t)
    {
        if (!isDict(t) || isConcrete(t)) return std::string();
        if (t.item == Base::Object) return "les valeurs d'un dictionnaire sont des valeurs (nombres, chaînes, clusters…), pas des objets";
        return "un dictionnaire a une clé et des valeurs d'un type précis : une chaîne ou un entier, et un type de valeur";
    }

    // La valeur initiale d'un dictionnaire (0.56) : ses entrées, s'il en a ; « what » la nomme, avec sa majuscule.
    void checkDictDefault(Type t, const Json& v, const std::string& what, const std::string& vi)
    {
        if (!isDict(t)) return;
        std::string lower = what;
        if (startsWith(lower, "La ")) lower[0] = 'l';
        if (const std::string fault = dictEntriesFault(t, v, lower); !fault.empty()) error(vi, "", fault);
    }

    // La valeur initiale d'une énumération (0.39), ou d'un tableau de ses valeurs : dans les fichiers, l'identifiant
    // d'une valeur ; pour le générateur, son nom C++. Sans valeur écrite, la première de l'énumération. « what »
    // nomme ce qui la porte, pour dire qu'elle ne convient pas.
    Json enumDefault(Type t, const Json& v, const std::string& what, const std::string& vi, const std::string& node)
    {
        const TypeInfo* type = result_.findType(t);
        if (!type || !type->isEnum || type->values.empty()) return Json();
        if (t.rank > 0) {
            Json list = Json::array();
            if (v.isArray())
                for (const Json& e : v.items()) list.push(enumDefault(t.element(), e, what, vi, node));
            else if (!v.isNull()) error(vi, node, what + " n'est pas un tableau.");
            return list;
        }
        if (v.isNull()) return Json(type->values[0].ident);
        if (const ValueInfo* value = v.isString() ? type->value(v.asString()) : nullptr) return Json(value->ident);
        error(vi, node, what + " n'est pas une valeur de l'énumération « " + type->name + " » (" + v.dumpInline() + ").");
        return Json(type->values[0].ident);
    }

    // Un type déclaré qui emploie un type nommé (0.38) : le projet doit l'avoir. Rend le nom qui manque, vide
    // si tout y est.
    std::string missingNamed(Type t) const
    {
        const std::string name = namedTypeOf(t);
        return name.empty() || result_.findType(name) ? std::string() : name;
    }

    // Variables globales du projet : nom, type et identifiant C++ (dans l'espace de noms flg).
    void buildGlobals()
    {
        std::set<std::string> names;
        std::set<std::string> idents;
        for (const Variable& g : project_.globals) {
            VarInfo info;
            info.id = g.id;
            info.name = g.name;
            info.scope = "global";
            info.def = g.def;
            info.base = g.base;
            info.constant = g.constant;
            info.type = typeOf(g.type);
            if (const std::string fault = dictTypeFault(info.type); !fault.empty())
                error("", "", "La variable globale « " + g.name + " » n'a pas de type valide : " + fault + ".");
            if (!isConcrete(info.type)) info.type = Type::F64;
            if (const std::string missing = missingNamed(info.type); !missing.empty()) {
                error("", "", "La variable globale « " + g.name + " » est d'un type que le projet n'a pas : « " + missing +
                                  " ». Créez-le dans la page des types, ou choisissez-en un autre.");
                info.type = Type::F64;
            }
            // Une énumération (0.39) : sa valeur initiale est l'une de ses valeurs.
            if (info.type.base == Base::Enum)
                info.def = enumDefault(info.type, g.def, "La valeur initiale de la variable globale « " + g.name + " »", "", "");
            checkNumberDefault(info.type, g.def, "La valeur initiale de la variable globale « " + g.name + " »", "");
            checkDictDefault(info.type, g.def, "La valeur initiale de la variable globale « " + g.name + " »", "");
            if (info.type == Type::Matrix && !isMatrixValue(g.def))
                error("", "", "La valeur initiale de la variable globale « " + g.name + " » n'est pas une matrice : ses lignes doivent avoir la même longueur.");
            if (g.constant && info.type == Type::Image)   // une image (0.50) : pas de valeur à écrire
                error("", "", "La variable globale « " + g.name +
                                  " » ne peut pas être une constante : une image n'a pas de valeur à écrire ; elle se crée pendant l'exécution, par un bloc de la famille Image.");
            if (g.constant && info.type == Type::Sound)   // un son (0.52) de même
                error("", "", "La variable globale « " + g.name +
                                  " » ne peut pas être une constante : un son n'a pas de valeur à écrire ; il se crée pendant l'exécution, par un bloc de la famille Son.");
            // Une référence (0.33) se crée pendant l'exécution, par un bloc « Obtenir » : constante, elle resterait non
            // créée. De même une liaison (0.35), qu'un bloc ouvre.
            if (g.constant && isObject(info.type))   // un objet (0.41) : seul « Instancier » en crée un
                error("", "", "La variable globale « " + g.name + " » ne peut pas être une constante : un objet se crée pendant l'exécution, par « Instancier ».");
            if (g.constant && (needsLink(info.type) || needsWeb(info.type) || needsSystem(info.type) || needsVideo(info.type) || needsBle(info.type)))
                error("", "", "La variable globale « " + g.name + " » ne peut pas être une constante : " + referenceName(info.type.base) +
                                  (needsWeb(info.type)           ? " se crée pendant l'exécution, par un bloc de la famille Web."
                                   : needsSystem(info.type)      ? " se trouve pendant l'exécution, par un bloc de la famille Système (« Trouver une fenêtre »)."
                                   : info.type == Type::Camera   ? " s'ouvre pendant l'exécution, par « Ouvrir une caméra »."
                                   : info.type == Type::Video    ? " s'ouvre pendant l'exécution, par « Créer une vidéo » ou « Ouvrir une vidéo »."
                                   : info.type == Type::Ble      ? " se connecte pendant l'exécution, par « Connecter un appareil BLE »."
                                   : info.type.base == Base::Ssh ? " se crée pendant l'exécution, par le bloc « Connexion SSH »."
                                                                 : " s'ouvre pendant l'exécution, par un bloc de la famille Liaisons."));
            else if (g.constant && isReference(info.type))
                error("", "", "La variable globale « " + g.name + " » ne peut pas être une constante : " + referenceName(info.type.base) +
                                  " se crée pendant l'exécution, par un bloc « Obtenir » de la famille Synchronisation.");
            if (g.name.empty()) error("", "", "Une variable globale du projet n'a pas de nom.");
            else if (!names.insert(g.name).second) error("", "", "Deux variables globales du projet portent le nom « " + g.name + " ».");
            const std::string base = variableIdent(g.name, "globale");
            std::string ident = base;
            for (int k = 2; !idents.insert(ident).second; ++k) ident = base + "_" + std::to_string(k);
            info.ident = "flg::" + ident;
            result_.globals[g.id] = info;
        }
    }

    // Les macros que définissent les options du projet (options.h, « defines ») : le compilateur les remplace partout, dans le
    // code généré comme ailleurs. Celui-ci n'emploie pas de nom en capitales ; un autre nom peut l'abîmer.
    void checkOptionDefines()
    {
        for (const std::string& name : optionMacroNames(project_)) {
            const bool capitals = std::none_of(name.begin(), name.end(), [](char c) { return c >= 'a' && c <= 'z'; });
            if (capitals && name != "T" && !startsWith(name, "FL_")) continue;
            report("warning", "", "", "", "", "Options du projet : la macro « " + name + " » peut remplacer un nom du code généré. Écrivez-la en capitales, sans FL_ au début.");
        }
    }

    // Macros du projet (vi vide) ou d'un VI (0.25) : un nom permis, une valeur d'une ligne. Depuis la 0.28,
    // la liste se lit dans l'ordre, ses directives emboîtées, deux fois : sans FL_DEBUG à partir de plain,
    // avec à partir de debug. Une macro n'est définie qu'une fois sur un même chemin, et une macro d'un VI
    // ne reprend pas le nom d'une macro du projet. Rend ce qui est défini au bout de la liste, dans les deux
    // mondes, et dit dans lives quelles lignes sont compilées.
    std::pair<MacroSet, MacroSet> checkMacros(const std::string& vi, const std::vector<Macro>& macros, const MacroSet& plain,
                                              const MacroSet& debug, std::vector<std::pair<bool, bool>>& lives)
    {
        const bool project = vi.empty();
        const std::string of = project ? "du projet" : "du VI";
        const auto what = [&](std::size_t k) {
            const Macro& m = macros[k];
            if (!m.isDefine()) return "Le #" + m.directive + " (ligne " + std::to_string(k + 1) + " des macros " + of + ")";
            return m.name.empty() ? "Une macro " + of + " (ligne " + std::to_string(k + 1) + ")" : "La macro « " + m.name + " » " + of;
        };
        for (std::size_t k = 0; k < macros.size(); ++k)
            for (const std::string& e : macroEntryErrors(macros[k], project_.standard)) macroDiag("error", vi, k, what(k) + " : " + e + ".");
        for (const auto& e : macroNestingErrors(macros)) macroDiag("error", vi, e.first, what(e.first) + " : " + e.second + ".");

        const MacroRun a = runMacros(macros, plain, project);
        const MacroRun b = runMacros(macros, debug, project);
        lives.clear();
        for (std::size_t k = 0; k < macros.size(); ++k) lives.push_back({a.live[k] != 0, b.live[k] != 0});
        // Une faute des deux lectures se dit une fois ; celle d'une seule, avec son mode.
        std::map<std::pair<std::size_t, std::string>, int> faults;
        for (const auto& f : a.faults) faults[f] |= 1;
        for (const auto& f : b.faults) faults[f] |= 2;
        for (const auto& f : faults) {
            std::string message = f.first.second;
            if (f.second == 1) message += " (sans FL_DEBUG : hors du mode Débogage)";
            if (f.second == 2) message += " (avec FL_DEBUG : en mode Débogage)";
            macroDiag("error", vi, f.first.first, message);
        }
        // #error : la compilation s'y arrêterait. Atteint dans les deux modes, c'est une erreur ; dans un
        // seul, un avertissement, qui laisse compiler dans l'autre.
        std::map<std::size_t, int> reached;
        for (const std::size_t k : a.errors) reached[k] |= 1;
        for (const std::size_t k : b.errors) reached[k] |= 2;
        for (const auto& r : reached) {
            const std::string text = trim(macros[r.first].value);
            const std::string message = "Le #error de la ligne " + std::to_string(r.first + 1) + " des macros " + of + " est atteint" +
                                        (r.second == 2 ? " en mode Débogage" : r.second == 1 ? " hors du mode Débogage" : "") +
                                        " : la compilation s'y arrêterait" + (text.empty() ? "." : " (« " + text + " »).");
            macroDiag(r.second == 3 ? "error" : "warning", vi, r.first, message);
        }
        return {a.defined, b.defined};
    }

    void macroDiag(const std::string& severity, const std::string& vi, std::size_t k, const std::string& message)
    {
        report(severity, vi, "", "", "", message);
        result_.diagnostics.back().macro = static_cast<int>(k);
    }

    // Variables partagées entre des tâches (0.29). Une variable du VI l'est quand ses accès viennent d'au
    // moins deux fils d'exécution, une tâche et ce qui l'entoure, ou deux tâches, et que l'un d'eux l'écrit.
    // Le contenu d'une boucle For aux tours parallèles (0.34) s'exécute dans plusieurs fils à la fois : une
    // variable qu'il écrit est partagée entre ses propres tours.
    // Une globale l'est quand une tâche y accède, elle-même ou par un sous-VI qu'elle appelle, de près ou de
    // loin, et que le projet l'écrit quelque part : savoir qui d'autre y accède en même temps demanderait de
    // suivre tous les appels, et un verrou de trop ne coûte qu'un peu de temps. Chaque lecture et chaque
    // écriture d'une variable partagée passe par un verrou (codegen) ; ce qu'il ne peut pas couvrir, un
    // registre qui travaille sur la variable, est refusé, et une mise à jour qui peut se perdre est signalée.
    void shareBetweenTasks()
    {
        std::set<std::string> reached;   // VI appelés depuis une tâche, de près ou de loin
        std::vector<std::string> pending;
        for (const auto& kv : taskCallees_)
            for (const std::string& callee : kv.second) pending.push_back(callee);
        while (!pending.empty()) {
            const std::string vi = pending.back();
            pending.pop_back();
            if (!project_.vis.count(vi) || !reached.insert(vi).second) continue;
            for (const std::string& callee : result_.vis[vi].callees) pending.push_back(callee);
        }
        std::set<std::string> globalsInTasks;
        for (const auto& kv : taskAccesses_) {
            ViAnalysis& va = result_.vis[kv.first];
            struct Use {
                std::set<std::string> contexts, writers, readers;
                std::map<std::string, std::set<std::string>> sections;   // par fil d'exécution : les sections de ses accès (0.33)
                std::set<std::string> many;                              // ceux qui s'exécutent à plusieurs à la fois (0.34)
                std::map<std::string, std::string> firstWrite;           // par fil : sa première écriture, pour y accrocher un message
            };
            std::map<std::string, Use> uses;
            for (const Access& a : kv.second) {
                if (a.dead) continue;   // code désactivé : il n'est pas généré
                Use& u = uses[a.var];
                u.contexts.insert(a.task);
                (a.write ? u.writers : u.readers).insert(a.task);
                u.sections[a.task].insert(a.section);
                if (a.many) u.many.insert(a.task);
                if (a.write && !u.firstWrite.count(a.task)) u.firstWrite[a.task] = a.node->id;
                const auto vit = va.vars.find(a.var);
                if (vit != va.vars.end() && vit->second.scope == "global" && (!a.task.empty() || reached.count(kv.first)))
                    globalsInTasks.insert(a.var);
            }
            for (auto& uk : uses) {
                const auto vit = va.vars.find(uk.first);
                if (vit == va.vars.end()) continue;
                const Use& u = uk.second;
                // Ses accès dans ce fil sont-ils tous dans une même section exclusive, sous le verrou commun ?
                const auto guarded = [&u](const std::string& c) {
                    const auto where = u.sections.find(c);
                    return where != u.sections.end() && where->second.size() == 1 && !where->second.begin()->empty();
                };
                // Des tours parallèles qui écrivent la même variable (0.34) : elle est partagée entre eux, et ce
                // qu'ils y écrivent se mêle, sauf sous une section exclusive qui tient ensemble ses accès.
                bool amongTurns = false;
                for (const std::string& c : u.writers) {
                    if (!u.many.count(c)) continue;
                    amongTurns = true;
                    if (guarded(c) || vit->second.constant) continue;
                    report("warning", kv.first, u.firstWrite.at(c), "", "",
                           "La variable « " + vit->second.name + " » est écrite dans une boucle For aux tours parallèles : ses tours l'écrivent en "
                           "même temps, dans un ordre qui change d'une exécution à l'autre. Pour une valeur propre à chaque tour, passez-la par un "
                           "fil ; pour un résultat par tour, sortez-le par un tunnel indexé ; pour un cumul, mettez la lecture et l'écriture dans "
                           "une même section exclusive, ou comptez avec un compteur atomique.");
                    break;
                }
                if (vit->second.scope == "global") continue;   // une globale : voir plus bas
                if ((u.contexts.size() < 2 && !amongTurns) || u.writers.empty()) continue;
                vit->second.shared = true;
                // Lire, puis écrire : une autre tâche qui l'écrit peut se glisser entre les deux.
                std::size_t taskWriters = 0;
                bool rmw = false;
                for (const std::string& c : u.writers) {
                    if (c.empty() || u.many.count(c)) continue;   // des tours parallèles : déjà dit
                    ++taskWriters;
                    // Une tâche qui ne la lit et ne l'écrit que dans une même section exclusive (0.33) : rien ne
                    // peut se glisser entre ses accès, toute écriture d'ailleurs attendant le verrou.
                    rmw = rmw || (u.readers.count(c) > 0 && !guarded(c));
                }
                if (rmw && taskWriters >= 2)
                    report("warning", kv.first, vit->second.firstNode, "", "",
                           "La variable « " + vit->second.name + " » est lue puis écrite par une tâche, et écrite par une autre en même temps : "
                           "une écriture peut se glisser entre une lecture et l'écriture qui la suit, et se perdre. Une section exclusive autour "
                           "de la lecture et de l'écriture les garde ensemble.");
            }
        }
        for (const std::string& g : globalsInTasks) {
            const auto git = result_.globals.find(g);
            if (git == result_.globals.end() || git->second.writes == 0 || git->second.constant) continue;
            git->second.shared = true;
            for (auto& vk : result_.vis) {
                const auto it = vk.second.vars.find(g);
                if (it != vk.second.vars.end()) it->second.shared = true;
            }
        }
        // Un registre qui travaille sur une variable partagée la lirait et l'écrirait sans son verrou.
        for (const auto& kv : taskAccesses_) {
            std::set<std::string> said;
            for (const Access& a : kv.second) {
                if (!a.shift || !a.write || a.dead) continue;
                const auto vit = result_.vis[kv.first].vars.find(a.var);
                if (vit == result_.vis[kv.first].vars.end() || !vit->second.shared || !said.insert(a.node->id + "\n" + a.var).second) continue;
                std::string pin;
                for (const Tunnel& t : a.node->tunnels)
                    if (t.kind == "shift" && t.var == a.var) pin = t.id;
                error(kv.first, a.node->id,
                      "Un registre de cette boucle travaille sur « " + vit->second.name + " », une variable que des tâches se partagent : il la "
                      "lirait et l'écrirait sans passer par son verrou. Employez un registre ordinaire, que la lecture de la variable initialise, "
                      "et écrivez-la après la boucle.",
                      pin);
            }
        }
        for (const auto& kv : argsInTasks_)
            for (const std::string& id : kv.second)
                error(kv.first, id, "Un nœud d'arguments ne s'emploie ni dans une tâche ni dans une boucle For aux tours parallèles : les "
                                    "arguments du VI se lisent et s'écrivent dans l'ordre, depuis le fil d'exécution du VI. Lisez-les avant, et "
                                    "faites-les entrer par un tunnel.");
    }

    // Ce que le catalogue dit d'un bloc réglé ainsi (« remarks ») : une popup à cocher sans aucune case.
    void sayRemarks(const std::string& vi)
    {
        for (const auto& kv : result_.vis[vi].nodes) {
            const NodeInfo& info = kv.second;
            if (info.kind != NodeKind::Block || !info.block || info.dead) continue;
            for (const Remark& remark : info.block->remarks)
                if (std::all_of(remark.when.begin(), remark.when.end(), [&](const LineCondition& c) { return holds(info, c); }))
                    report("warning", vi, kv.first, "", "", remark.text);
        }
    }

    // Le #define d'une macro remplace son nom partout dans le code : une variable du VI, ou une globale
    // qu'il emploie, ne peut pas porter le même nom en C++.
    void checkMacroClashes(const Vi& vi)
    {
        // Toutes les branches comptent : la macro que définit l'une ou l'autre remplacerait la variable.
        const std::set<std::string> projectNames = projectMacroNames(project_);
        std::set<std::string> macros = macroNames(vi.macros);
        macros.insert(projectNames.begin(), projectNames.end());
        if (macros.empty()) return;
        const ViAnalysis& va = result_.vis[vi.name];
        std::set<std::string> said;
        for (const auto& vk : va.vars) {
            const std::string& ident = vk.second.ident;
            const std::size_t colon = ident.rfind(':');
            const std::string bare = colon == std::string::npos ? ident : ident.substr(colon + 1);
            if (!macros.count(bare) || !said.insert(bare).second) continue;
            // Une globale qui s'écrit comme une macro du projet : déjà dite, au niveau du projet.
            if (colon != std::string::npos && projectNames.count(bare)) continue;
            error(vi.name, "", "La variable « " + vk.second.name + " » s'écrit « " + bare +
                                   " » en C++, comme une macro : le #define la remplacerait dans le code. Renommez l'une ou l'autre.");
        }
    }

    // Accès à une variable, avec sa position sur la feuille (les coordonnées d'un nœud sont relatives
    // au cadre qui le contient).
    // Un registre qui travaille sur une variable (0.20) compte pour deux accès, une lecture et une
    // écriture, portés par sa boucle à la hauteur du registre.
    struct Access {
        const Node* node;
        double x;
        double y;
        bool conditional;   // dans une boucle For, une condition ou un cadre lié au mode de build : peut ne pas s'exécuter
        std::string var;    // identifiant de la variable
        bool write;
        std::string task;   // la tâche qui le contient, la plus proche (0.29) ; vide hors de toute tâche
        bool shift = false; // un registre qui travaille sur la variable
        bool dead = false;  // dans le cadre qu'une désactivation écarte : rien n'en est généré (0.29)
        std::string section;   // la section exclusive qui le contient, la plus proche (0.33) ; vide hors de toute section
        bool many = false;     // dans une boucle For aux tours parallèles (0.34) : ce code s'exécute dans plusieurs fils à la fois
    };

    // task : le fil d'exécution du diagramme, sa tâche la plus proche ou sa boucle For aux tours parallèles
    // la plus proche (0.34) ; many : une telle boucle le contient, à quelque profondeur que ce soit.
    void collectAccesses(const Diagram& d, double ox, double oy, bool conditional, ViAnalysis& va, std::vector<Access>& out,
                         const std::string& task = std::string(), bool dead = false, const std::string& section = std::string(),
                         bool many = false)
    {
        for (const Node& n : d.nodes) {
            if (n.type == kNodeVar)
                out.push_back({&n, ox + n.x, oy + n.y, conditional, n.props["var"].asString(), isWrite(n), task, false, dead, section, many});
            else if (n.type == kNodeSubVi) {
                const std::string callee = n.props["vi"].asString();
                if (!callee.empty() && std::find(va.callees.begin(), va.callees.end(), callee) == va.callees.end())
                    va.callees.push_back(callee);
                if (!task.empty() && !callee.empty() && !dead) taskCallees_[currentVi_].insert(callee);   // appelé dans une tâche (0.29)
            } else if (n.type == kNodeCode) {
                // Les VI que son texte appelle par leur nom (0.55), comme des sous-VI.
                for (const NamedCall& call : namedCalls(n.props[kCodeText].asString(), codeNames_)) {
                    for (const std::string& callee : codeNames_.at(call.ident)) {
                        if (std::find(va.callees.begin(), va.callees.end(), callee) == va.callees.end()) va.callees.push_back(callee);
                        if (!task.empty() && !dead) taskCallees_[currentVi_].insert(callee);
                    }
                }
            } else if (n.type == kNodeInvoke || n.type == kNodeNew || n.type == kNodeDelete || n.type == kNodeObjProp || n.type == kNodeParent) {
                // Les membres de classe qu'il appelle (0.41), comme des sous-VI ; les accesseurs (0.42) ; « Méthode parente » (0.44).
                for (const std::string& callee : memberCallees(n, currentVi_)) {
                    if (std::find(va.callees.begin(), va.callees.end(), callee) == va.callees.end()) va.callees.push_back(callee);
                    if (!task.empty() && !dead) taskCallees_[currentVi_].insert(callee);
                }
            } else if (!task.empty() && !dead && (n.type == kNodeArgCount || n.type == kNodeArgNext || n.type == kNodeArgWrite)) {
                argsInTasks_[currentVi_].push_back(n.id);
            } else if (!task.empty() && !dead && objectOperator(n.type)) {
                operatorTaskNodes_[currentVi_].insert(n.id);   // un bloc qui peut appliquer un opérateur d'une classe (0.46)
            }
            // Une boucle While ou cadencée s'exécute toujours au moins une fois, les cadres d'une séquence
            // aussi, comme le cadre retenu d'une désactivation ; une boucle For ou un cas, pas forcément, ni
            // un cadre qui dépend du mode de build. Dans une gestion d'erreur, seul « Dans tous les cas »
            // s'exécute à coup sûr : une erreur peut interrompre « Essayer », et l'autre cadre l'attend.
            // Une tâche (0.29) s'exécute toute ; ce qu'elle contient est dans son fil d'exécution à elle.
            // Une section exclusive (0.33) aussi, sous son verrou. Une structure de spécialisation (0.57) n'a, pour
            // chaque type, que le cadre qu'il choisit, et il s'exécute toujours : ceux qu'il écarte sont analysés
            // comme du code désactivé, qui n'écrit rien à coup sûr.
            const bool sure = n.type == kNodeWhile || n.type == kNodeTimed || n.type == kNodeSequence || n.type == kNodeTask ||
                              n.type == kNodeExclusive || n.type == kNodeSpecialize ||
                              (n.type == kNodeDisable && disableState(n) != kDisableDebug && disableState(n) != kDisableMacro);
            const bool threads = n.type == kNodeTask || isParallel(n);   // son cadre a son fil d'exécution, ou plusieurs
            const std::string inner = threads ? n.id : task;
            // Seule une section qui tient le verrou des variables partagées les garde ensemble ; celle qui tient un
            // verrou câblé n'exclut que les sections du même verrou.
            bool ownLock = false;
            if (n.type == kNodeExclusive)
                for (const Wire& w : d.wires) ownLock = ownLock || (w.to.node == n.id && w.to.pin == kPinLock);
            const std::string innerSection = n.type == kNodeExclusive && !ownLock ? n.id : (threads ? std::string() : section);
            const std::string state = n.type == kNodeDisable ? disableState(n) : std::string();
            for (std::size_t f = 0; f < n.frames.size(); ++f) {
                const bool runs = sure || (n.type == kNodeTry && f == kTryFinally);
                // Le cadre écarté d'une désactivation à l'état fixe ne compte pas pour les tâches (0.29).
                const bool skipped = (state == kDisableOn && f == 1) || (state == kDisableOff && f == 0);
                collectAccesses(n.frames[f], ox + n.x, oy + n.y, conditional || !runs, va, out, inner, dead || skipped, innerSection,
                                many || isParallel(n));
            }
            // Une structure d'événements (format 46) écoute des commandes : autant de lectures, qu'elle porte. La variable
            // compte ainsi parmi celles dont le VI se sert, même si aucun accès ne la lit.
            for (const std::string& heard : eventVars(n)) out.push_back({&n, ox + n.x, oy + n.y, conditional, heard, false, task, false, dead, section, many});
            for (const Tunnel& t : n.tunnels) {
                if (t.var.empty() || t.kind != "shift") continue;
                const bool inside = conditional || !sure;   // une boucle For peut ne faire aucun tour
                out.push_back({&n, ox + n.x, oy + n.y + t.y, inside, t.var, false, task, true, dead, section, many});
                out.push_back({&n, ox + n.x, oy + n.y + t.y, inside, t.var, true, task, true, dead, section, many});
            }
        }
    }

    // Variables d'un VI et interface qu'elles lui donnent : ses entrées et ses sorties, de haut en
    // bas sur la feuille. Le type d'une variable « automatique » est complété pendant l'analyse.
    void buildInterface(const Vi& vi)
    {
        ViAnalysis& va = result_.vis[vi.name];
        std::vector<Access> accesses;
        currentVi_ = vi.name;
        collectAccesses(vi.diagram, 0, 0, false, va, accesses);
        taskAccesses_[vi.name] = accesses;   // pour les variables partagées entre des tâches (0.29)
        // Le constructeur d'une classe dérivée (0.44) appelle celui de sa base, par « Méthode parente » ou de lui-même.
        if (vi.role == kRoleConstructor && vi.isMember()) {
            bool parent = false;
            forEachNode(vi.diagram, [&](const Node& n) { parent = parent || n.type == kNodeParent; });
            const std::string base = parent ? std::string() : implicitBaseConstructor(vi);
            if (!base.empty() && std::find(va.callees.begin(), va.callees.end(), base) == va.callees.end()) va.callees.push_back(base);
        }
        std::set<std::string>& conditional = conditionalNodes_[vi.name];

        for (const Variable& v : vi.variables) {
            VarInfo info;
            info.id = v.id;
            info.name = v.name;
            info.scope = v.scope;
            info.def = v.def;
            info.base = v.base;
            Type declared = typeOf(v.type);
            if (const std::string missing = missingNamed(declared); !missing.empty()) {
                error(vi.name, "", "La variable « " + v.name + " » est d'un type que le projet n'a pas : « " + missing +
                                       " ». Créez-le dans la page des types, ou choisissez-en un autre.");
                declared = Type::F64;
            }
            if (const std::string fault = dictTypeFault(declared); !fault.empty()) {
                error(vi.name, "", "La variable « " + v.name + " » n'a pas de type valide : " + fault + ".");
                declared = Type::F64;
            }
            if (declared.base == Base::Enum)   // une énumération (0.39) : sa valeur initiale est l'une de ses valeurs
                info.def = enumDefault(declared, v.def, "La valeur initiale de la variable « " + v.name + " »", vi.name, "");
            checkNumberDefault(declared, v.def, "La valeur initiale de la variable « " + v.name + " »", vi.name);
            checkDictDefault(declared, v.def, "La valeur initiale de la variable « " + v.name + " »", vi.name);
            // Un type générique (0.55), « any », « num », « any[] », « num[] » : celui d'une entrée ou d'une sortie d'un VI
            // générique, que chaque appel déduit. Une variable locale prend le type automatique, ou le sien.
            const bool generic = isGenericBase(declared.base) && !hasItem(declared);
            if (generic && v.scope != "in" && v.scope != "out" && v.scope != kScopeInOut) {
                error(vi.name, "", "La variable locale « " + v.name + " » ne peut pas être générique : seules une entrée et une sortie du VI le "
                                   "sont. Choisissez son type, ou le type automatique.");
                declared = Type::Unknown;
            }
            if (isConcrete(declared)) {
                info.type = declared;
            } else if (generic && isGenericBase(declared.base)) {
                info.type = declared;
                va.iface.generic = true;
            } else if (v.scope == "in" || v.scope == kScopeInOut) {
                info.type = Type::F64;    // une entrée a toujours un type déclaré
            } else {
                info.automatic = true;
            }
            if (declared == Type::Matrix && !isMatrixValue(v.def))
                error(vi.name, "", "La valeur initiale de la variable « " + v.name + " » n'est pas une matrice : ses lignes doivent avoir la même longueur.");
            va.vars[v.id] = info;
        }

        // Accès : décompte, et place de chaque variable (son accès le plus haut, puis le plus à gauche).
        std::map<std::string, std::tuple<double, double, std::string>> place;
        for (const Access& a : accesses) {
            if (a.conditional) conditional.insert(a.node->id);
            const std::string& id = a.var;
            auto it = va.vars.find(id);
            if (it == va.vars.end()) {
                const auto git = result_.globals.find(id);
                if (git == result_.globals.end()) continue;   // variable disparue : signalée par describe
                VarInfo info = git->second;
                info.reads = 0;
                info.writes = 0;
                it = va.vars.insert({id, info}).first;
            }
            VarInfo& v = it->second;
            ++(a.write ? v.writes : v.reads);
            if (v.scope == "global") ++(a.write ? result_.globals[id].writes : result_.globals[id].reads);
            const auto key = std::make_tuple(a.y, a.x, a.node->id);
            const auto pit = place.find(id);
            if (pit == place.end() || key < pit->second) {
                place[id] = key;
                v.firstNode = a.node->id;
            }
        }

        // Noms : uniques parmi les variables du VI, et distincts de ceux des globales du projet.
        std::set<std::string> globalNames;
        for (const auto& gk : result_.globals) globalNames.insert(gk.second.name);
        std::set<std::string> names;
        for (const Variable& v : vi.variables) {
            const std::string& node = va.vars[v.id].firstNode;
            if (v.name.empty()) error(vi.name, node, "Cette variable n'a pas de nom.");
            else if (!names.insert(v.name).second) error(vi.name, node, "Deux variables portent le nom « " + v.name + " ».");
            else if (globalNames.count(v.name))
                error(vi.name, node, "La variable « " + v.name + " » porte le nom d'une variable globale du projet.");
        }

        // Identifiants C++ : les entrées, puis les sorties, puis les locales. Dans un membre de classe (0.41), aucun ne
        // prend le nom d'un attribut ou d'un membre : il le masquerait.
        std::set<std::string> idents;
        if (const auto taken = classIdents_.find(vi.cls); vi.isMember() && taken != classIdents_.end()) idents = taken->second;
        const auto uniqueIdent = [&](const std::string& base, const std::string& altSuffix) {
            std::string id = base;
            if (idents.count(id) && !altSuffix.empty()) id = base + altSuffix;
            for (int k = 2; idents.count(id); ++k) id = base + "_" + std::to_string(k);
            idents.insert(id);
            return id;
        };
        for (const char* scope : {"in", "inout", "out", "local"}) {
            for (const Variable& v : vi.variables) {
                if (v.scope != scope) continue;
                const bool out = v.scope == "out";
                const char* fallback = v.scope == "in" ? "entree" : v.scope == kScopeInOut ? "entree_sortie" : (out ? "sortie" : "variable");
                va.vars[v.id].ident = uniqueIdent(variableIdent(v.name, fallback), out ? "_out" : "");
            }
        }

        // Interface : entrées et sorties, rangées selon leur place sur la feuille ; une variable sans
        // accès vient après les autres, dans l'ordre de la table.
        std::vector<std::pair<std::tuple<int, double, double, std::size_t>, const Variable*>> ranked;
        for (std::size_t k = 0; k < vi.variables.size(); ++k) {
            const Variable& v = vi.variables[k];
            const auto pit = place.find(v.id);
            if (pit == place.end()) ranked.push_back({std::make_tuple(1, 0.0, 0.0, k), &v});
            else ranked.push_back({std::make_tuple(0, std::get<0>(pit->second), std::get<1>(pit->second), k), &v});
        }
        std::sort(ranked.begin(), ranked.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
        // Une entrée répétable (0.18) et une sortie répétable (0.21) : une de chaque au plus par VI, et
        // des tableaux. Le type d'une sortie automatique n'est connu qu'après l'analyse de son diagramme :
        // c'est alors qu'on vérifie qu'il en est un (analyzeVi, à la mise à jour de l'interface).
        const Variable* repeated = nullptr;
        const Variable* repeatedOut = nullptr;
        // Un membre de classe (0.41) : un constructeur ne rend rien, un destructeur ne prend ni ne rend rien, et aucun
        // membre n'a d'entrée ni de sortie répétable.
        if (vi.isMember()) {
            for (const Variable& v : vi.variables) {
                const std::string& node = va.vars[v.id].firstNode;
                if (vi.role == kRoleConstructor && (v.scope == "out" || v.scope == kScopeInOut))
                    error(vi.name, node, "Un constructeur ne rend rien : « " + v.name + " » ne peut pas en être une sortie. "
                                         "L'objet est ce que rend « Instancier ».");
                else if (vi.role == kRoleDestructor && v.scope != "local")
                    error(vi.name, node, "Un destructeur n'a ni entrée ni sortie : « " + v.name + " » ne peut en être une. "
                                         "Il s'exécute aussi quand l'objet est détruit sans « Détruire ».");
                else if (v.repeat)
                    error(vi.name, node, "« " + v.name + " » ne peut pas être répétable : un membre de classe n'a ni entrée ni sortie répétable.");
            }
        }
        for (const Variable& v : vi.variables) {
            if (!v.repeat || vi.isMember()) continue;
            const std::string& node = va.vars[v.id].firstNode;
            const bool out = v.scope == "out";
            if (v.scope != "in" && !out)
                error(vi.name, node, "« " + v.name + " » ne peut pas être répétable : seules une entrée et une sortie du VI le sont "
                                     "(ni une entrée et sortie, ni une variable locale).");
            else if (!out && !va.vars[v.id].type.isArray())
                error(vi.name, node, "L'entrée répétable « " + v.name + " » doit être un tableau : le VI y lit les valeurs reçues, "
                                     "une par entrée de l'appel.");
            else if (out && isConcrete(va.vars[v.id].type) && !va.vars[v.id].type.isArray())
                error(vi.name, node, notArrayOutput(v.name));
            else if (out && repeatedOut)
                error(vi.name, node, "Un VI n'a qu'une sortie répétable : « " + repeatedOut->name + " » et « " + v.name + " » le sont toutes deux.");
            else if (!out && repeated)
                error(vi.name, node, "Un VI n'a qu'une entrée répétable : « " + repeated->name + " » et « " + v.name + " » le sont toutes deux.");
            else
                (out ? repeatedOut : repeated) = &v;
        }
        for (const auto& r : ranked) {
            const Variable& v = *r.second;
            if (v.scope == "local") continue;
            const VarInfo& info = va.vars[v.id];
            Terminal t;
            t.id = v.id;
            t.name = v.name;
            t.ident = info.ident;
            t.type = info.type;
            t.def = info.type.base == Base::Enum ? info.def : v.def;   // une énumération : le nom C++ de sa valeur initiale
            t.base = v.base;
            t.inout = v.scope == kScopeInOut;
            t.repeats = &v == repeated || &v == repeatedOut;
            if (v.scope != "out") va.iface.inputs.push_back(t);
            if (v.scope != "in") va.iface.outputs.push_back(t);
        }
        // Forme de la fonction (0.22) : celle de l'entrée répétable, ou de la sortie répétable seule. Le
        // VI principal reçoit ses valeurs de la ligne de commande, en un tableau ; la liste variable du C
        // ne transmet que des scalaires que le C sait promouvoir.
        const Variable* carrier = repeated ? repeated : repeatedOut;
        va.iface.form = carrier ? carrier->form : std::string();
        if (!va.iface.form.empty()) {
            const std::string& node = va.vars[carrier->id].firstNode;
            const Type element = va.vars[carrier->id].type.element();
            if (vi.name == project_.mainVi) {
                error(vi.name, node, "Le VI principal reçoit ses valeurs de la ligne de commande, en un tableau : « " + carrier->name +
                                         " » y garde la forme tableau.");
                va.iface.form.clear();
            } else if (va.iface.form == "c" && repeated && element != Type::Bool && !isNumeric(element)) {
                error(vi.name, node, "La liste variable du C ne transmet que des entiers, des flottants et des booléens : les valeurs de « " +
                                         carrier->name + " » sont de type " + typeLabel(element) +
                                         ". Choisissez la forme tableau ou le modèle variadique.");
                va.iface.form.clear();
            }
        }
        // L'entrée répétable vient la dernière, et la sortie répétable aussi : l'appel s'étire par le bas,
        // comme Additionner.
        std::stable_partition(va.iface.inputs.begin(), va.iface.inputs.end(), [](const Terminal& t) { return !t.repeats; });
        std::stable_partition(va.iface.outputs.begin(), va.iface.outputs.end(), [](const Terminal& t) { return !t.repeats; });
    }

    // Ce qu'attendent, d'une valeur, les entrées qu'elle nourrit : des valeurs connues d'avance, ou un chemin du disque.
    struct Expected {
        std::vector<Json> values;         // dans l'ordre où on les rencontre, sans doublon
        std::string path;                 // « open », « save », « folder » ou « any » ; vide : pas un chemin
        std::vector<std::string> files;   // les sortes de fichiers proposées, sans doublon
        bool ihm = false;                 // l'ID d'un élément de l'IHM (format 54)

        void add(const Json& v)
        {
            const std::string text = v.dumpInline();
            if (std::none_of(values.begin(), values.end(), [&](const Json& w) { return w.dumpInline() == text; })) values.push_back(v);
        }
        void addPath(const std::string& kind, const std::vector<std::string>& filters)
        {
            if (kind.empty()) return;
            path = mergePathKinds(path, kind);
            for (const std::string& f : filters)
                if (std::find(files.begin(), files.end(), f) == files.end()) files.push_back(f);
        }
    };

    // Valeurs attendues par l'entrée varId d'un VI : où que la variable soit lue, ce que sa valeur va
    // piloter. Le sélecteur d'une condition attend les valeurs de ses cas ; l'entrée d'un sous-VI, celles
    // que ce sous-VI attend ; l'entrée d'un bloc, celles que sa définition déclare (« values »). La valeur
    // se suit à travers les tunnels d'entrée des structures, pas à travers un calcul : ce qu'un bloc en
    // fait n'est plus elle. Dans l'ordre où on les rencontre, sans doublon. Un VI qui s'appelle lui-même
    // ne s'attend pas : un appel déjà en cours de parcours ne rend rien.
    // Du même parcours : le chemin du disque que la valeur est, quand elle va à l'entrée d'un bloc qui en attend un
    // (« path ») ou à celle d'un sous-VI qui l'y mène ; et l'ID d'un élément de l'IHM, quand elle va à l'entrée « ID » d'un
    // nœud « Propriétés » ou « Méthode » (format 54). Un réglage écrit par « Propriétés » attend ses valeurs : un choix, une
    // couleur.
    Expected expectedValues(const std::string& viName, const std::string& varId)
    {
        const std::string key = viName + '\n' + varId;
        const auto done = expected_.find(key);
        if (done != expected_.end()) return done->second;
        Expected out;
        const auto vit = project_.vis.find(viName);
        if (vit == project_.vis.end() || !expecting_.insert(key).second) return out;
        collectExpected(vit->second.diagram, varId, out);
        expecting_.erase(key);
        expected_[key] = out;
        return out;
    }

    // Les lectures de la variable, à toutes les profondeurs.
    void collectExpected(const Diagram& d, const std::string& varId, Expected& out)
    {
        for (const Node& n : d.nodes) {
            if (n.type == kNodeVar && !isWrite(n) && n.props["var"].asString() == varId) followExpected(d, n.id, "out", out);
            for (const Diagram& f : n.frames) collectExpected(f, varId, out);
        }
    }

    // Les broches qu'alimente la sortie pin du nœud node, dans le diagramme d (la face intérieure d'une
    // structure quand node est la structure dont d est un cadre).
    void followExpected(const Diagram& d, const std::string& node, const std::string& pin, Expected& out)
    {
        for (const Wire& w : d.wires) {
            if (w.from.node != node || w.from.pin != pin) continue;
            const Node* target = d.findNode(w.to.node);
            if (!target) continue;   // la face intérieure de la structure qui contient d : un tunnel de sortie
            if (target->type == kNodeCase && w.to.pin == kPinSelector) {
                for (const Diagram& f : target->frames) {
                    if (!f.values.isArray()) continue;
                    for (const Json& v : f.values.items()) out.add(v);
                }
            } else if (target->type == kNodeSubVi) {
                const Expected inner = expectedValues(target->props["vi"].asString(), w.to.pin);
                for (const Json& v : inner.values) out.add(v);
                out.addPath(inner.path, inner.files);
                out.ihm = out.ihm || inner.ihm;
            } else if ((target->type == kNodeIhmProp || target->type == kNodeIhmCall) && w.to.pin == kPinIhmId) {
                out.ihm = true;
            } else if (IhmKey key; target->type == kNodeIhmProp && ihmKey(w.to.pin.substr(w.to.pin.compare(0, 1, "=") == 0 ? 1 : 0), key)) {
                for (const Json& v : key.values) out.add(v);
            } else if (target->isStructure()) {
                const Tunnel* t = target->findTunnel(w.to.pin);
                if (!t || t->kind != "in" || t->indexing) continue;
                for (const Diagram& f : target->frames) followExpected(f, target->id, t->id, out);
            } else if (const BlockDef* b = project_.blocks.find(target->type)) {
                for (const PinDef& p : b->inputsFor(target->props)) {
                    if (p.id != w.to.pin) continue;
                    for (const Json& v : p.values) out.add(v);
                    out.addPath(p.path, p.files);
                }
            }
        }
    }

    // Les constantes de texte dont la valeur va à l'entrée « ID » d'un nœud de l'IHM (format 54), à toutes les profondeurs.
    void collectIds(const Diagram& d, std::vector<std::pair<std::string, std::string>>& ids)
    {
        for (const Node& n : d.nodes) {
            if (n.type == "const.string" && n.props["value"].isString()) {
                Expected wanted;
                followExpected(d, n.id, "out", wanted);
                if (wanted.ihm) ids.push_back({n.id, n.props["value"].asString()});
            }
            for (const Diagram& f : n.frames) collectIds(f, ids);
        }
    }

    // Parcours en profondeur : un VI est analysé après les sous-VI qu'il appelle.
    void visit(const std::string& name)
    {
        int& st = state_[name];
        if (st != 0) return;
        st = 1;
        const Vi& vi = project_.vis.at(name);
        for (const std::string& callee : result_.vis[name].callees) {
            if (!project_.vis.count(callee)) continue;
            const int cs = state_[callee];
            if (cs == 1) {
                recursiveCalls_.insert({name, callee});   // callee est en cours d'analyse : récursion
                continue;
            }
            visit(callee);
        }
        // Un VI générique (0.55) : son analyse, T inconnu, ne voit pas ce qui dépend de T. Ses diagnostics attendent celles de
        // ses instances, qui disent lesquels valent (finishInstances).
        const std::size_t mark = result_.diagnostics.size();
        analyzeVi(vi);
        if (result_.vis[name].iface.generic) {
            ownDiagnostics_[name].assign(result_.diagnostics.begin() + static_cast<std::ptrdiff_t>(mark), result_.diagnostics.end());
            result_.diagnostics.resize(mark);
        }
        state_[name] = 2;
    }

    void analyzeVi(const Vi& vi)
    {
        ViAnalysis& va = result_.vis[vi.name];
        viNodeIds_.clear();
        forEachNode(vi.diagram, [&](const Node& n) { viNodeIds_.insert(n.id); });
        conditional_ = &conditionalNodes_[vi.name];

        // Le type d'une variable « automatique » est le type commun de ce qu'on y écrit. Or ce qu'on
        // y écrit peut dépendre de ce qu'on y lit : on analyse, on élargit, et on recommence tant
        // qu'un type change. Un type ne peut que s'élargir (inconnu, puis entier, puis flottant) :
        // le nombre de passes est borné.
        std::size_t automatic = 0;
        for (const auto& kv : va.vars) automatic += kv.second.automatic ? 1 : 0;
        const std::size_t mark = result_.diagnostics.size();
        for (std::size_t pass = 0;; ++pass) {
            inferred_.clear();
            va.sequence.clear();
            for (auto& kv : va.vars) kv.second.surelyWritten = false;
            va.order = analyzeDiagram(vi, va, vi.diagram, nullptr, 0);
            bool widened = false;
            for (auto& kv : va.vars) {
                VarInfo& v = kv.second;
                const Type seen = v.automatic ? inferred_[kv.first] : Type::Unknown;
                if (seen == Type::Unknown) continue;
                const Type wider = isConcrete(v.type) ? unifyTypes(v.type, seen) : seen;
                if (wider != Type::Unknown && wider != v.type) {
                    v.type = wider;
                    widened = true;
                }
            }
            if (!widened || pass > 2 * automatic) break;
            result_.diagnostics.erase(result_.diagnostics.begin() + static_cast<std::ptrdiff_t>(mark), result_.diagnostics.end());
        }

        // Accès câblés : une lecture d'où ne part aucun fil ne lit rien, une écriture sans fil n'écrit rien.
        // Ce qui se trouve dans un cadre désactivé n'est pas généré : ni ses accès ni ses appels ne comptent.
        va.liveCallees.clear();
        std::map<std::string, int> alive;   // par variable : accès situés hors de tout cadre désactivé
        for (const auto& kv : va.nodes) {
            const NodeInfo& info = kv.second;
            if (info.dead) continue;
            if (!info.var.empty()) ++alive[info.var];
            // Les VI qu'un nœud de code appelle par leur nom (0.55).
            for (const std::string& callee : info.named)
                if (std::find(va.liveCallees.begin(), va.liveCallees.end(), callee) == va.liveCallees.end()) va.liveCallees.push_back(callee);
            // Les nœuds de l'appel (0.55) : la fonction reçoit le lieu de l'appel, ou le texte d'une entrée, en argument caché.
            if (info.kind == NodeKind::CallSite) va.iface.callSite = true;
            if (info.kind == NodeKind::ArgText && !info.argVar.empty())
                for (Terminal& t : va.iface.inputs)
                    if (t.id == info.argVar) t.texted = true;
            if (info.kind == NodeKind::SubVi && !info.callee.empty() &&
                std::find(va.liveCallees.begin(), va.liveCallees.end(), info.callee) == va.liveCallees.end())
                va.liveCallees.push_back(info.callee);
            // Les membres de classe qu'appelle un nœud d'une classe (0.41), les accesseurs de « Propriétés » (0.42), le membre
            // de la base qu'exécute « Méthode parente » (0.44). « Instancier » amène aussi ce que demande un objet de sa
            // classe (classNeeds). Une méthode virtuelle pure n'a pas de code : rien à compiler.
            if (info.node && (info.node->type == kNodeInvoke || info.node->type == kNodeNew || info.node->type == kNodeDelete ||
                              info.node->type == kNodeObjProp || info.node->type == kNodeParent)) {
                std::vector<std::string> needed = memberCallees(*info.node, vi.name);
                if (info.node->type == kNodeNew)
                    if (const TypeInfo* t = result_.findType(info.node->props["type"].asString()); t && t->isClass)
                        for (const std::string& key : classNeeds(*t)) needed.push_back(key);
                for (const std::string& callee : needed)
                    if (!isPureMember(callee) && std::find(va.liveCallees.begin(), va.liveCallees.end(), callee) == va.liveCallees.end())
                        va.liveCallees.push_back(callee);
            }
            // Les opérateurs des classes qu'applique un bloc (0.46).
            for (const std::string& callee : info.operators)
                if (!isPureMember(callee) && std::find(va.liveCallees.begin(), va.liveCallees.end(), callee) == va.liveCallees.end())
                    va.liveCallees.push_back(callee);
            // Registre sur une variable (0.20) : il la lit si sa valeur sert, dedans ou après la boucle, et
            // il y écrit si une autre valeur que la sienne lui revient à droite.
            for (const auto& rv : info.registerVars) {
                const auto var = va.vars.find(rv.second);
                if (var == va.vars.end()) continue;
                ++alive[rv.second];
                if (info.innerUsed.count(rv.first) || info.usedOut.count(rv.first)) ++var->second.liveReads;
                if (info.innerIn.empty()) continue;
                const auto next = info.innerIn[0].find(rv.first);
                if (next != info.innerIn[0].end() && next->second.connected &&
                    !(next->second.source.node == info.node->id && next->second.source.pin == rv.first))
                    ++var->second.liveWrites;
            }
            // Nœuds d'arguments (0.22) : « Argument suivant » et « Nombre d'arguments » lisent l'entrée
            // répétable ; « Écrire l'argument suivant », câblé, écrit dans la sortie répétable.
            if (!info.argVar.empty() && va.vars.count(info.argVar)) {
                ++alive[info.argVar];
                const bool input = va.iface.repeatedInput() && va.iface.repeatedInput()->id == info.argVar;
                if ((info.kind == NodeKind::ArgNext || info.kind == NodeKind::ArgCount) && input) ++va.vars[info.argVar].liveReads;
                if (info.kind == NodeKind::ArgWrite && info.in.count("in") && info.in.at("in").connected) ++va.vars[info.argVar].liveWrites;
            }
            if (info.var.empty()) continue;
            const bool liveRead = info.kind == NodeKind::VarRead && info.usedOut.count("out");
            const bool liveWrite = info.kind == NodeKind::VarWrite && info.in.count("in") && info.in.at("in").connected;
            if (liveRead) ++va.vars[info.var].liveReads;
            if (liveWrite) ++va.vars[info.var].liveWrites;
            // Sous la liste du C (0.22), un accès câblé à l'entrée ou à la sortie répétable la prendrait pour
            // un tableau ; un accès sans fil, qui ne fait rien, reste permis : il donne accès à ses propriétés.
            if (liveRead || liveWrite) refuseListAccess(vi, *info.node, info.var, liveRead ? "out" : "in");
        }
        for (const auto& kv : va.vars) {
            if (kv.second.scope != "global") continue;
            result_.globals[kv.first].liveReads += kv.second.liveReads;
            result_.globals[kv.first].liveWrites += kv.second.liveWrites;
        }
        checkMemberInheritance(vi, va);
        // Variable automatique restée sans type. Si une écriture y est câblée, c'est le plus souvent la
        // conséquence d'une erreur déjà signalée en amont ; sinon il faut le dire.
        bool errors = false;
        for (std::size_t k = mark; k < result_.diagnostics.size(); ++k)
            errors = errors || (result_.diagnostics[k].severity == "error" && result_.diagnostics[k].vi == vi.name);
        for (const auto& kv : va.vars) {
            const VarInfo& v = kv.second;
            if (!v.automatic || isConcrete(v.type)) continue;
            // Un VI générique (0.55), T inconnu : le type de la variable dépend sans doute de T ; ses instances le disent.
            if (va.iface.generic && va.param.base == Base::Unknown) continue;
            // Une variable locale sans aucun accès, ou dont tous les accès sont dans du code désactivé, ne
            // produit rien ; une sortie, elle, est dans la signature du VI : il lui faut un type.
            if (alive[kv.first] == 0 && v.scope != "out") continue;
            if (v.liveWrites == 0)
                error(vi.name, v.firstNode,
                      "Le type de la variable « " + v.name + " » est indéterminé : câblez une écriture, ou précisez son type dans ses propriétés.");
            else if (!errors)
                error(vi.name, v.firstNode,
                      "Le type de la variable « " + v.name + " » ne se déduit pas de ce qu'on y écrit, qui dépend d'elle-même : précisez-le dans ses propriétés.");
        }
        for (Terminal& t : va.iface.inputs) {
            const VarInfo& v = va.vars[t.id];
            t.read = v.liveReads > 0;
            t.written = v.liveWrites > 0;
        }
        for (Terminal& t : va.iface.outputs) {
            const VarInfo& v = va.vars[t.id];
            t.type = v.type;
            t.read = v.liveReads > 0;
            t.written = v.liveWrites > 0;
            // Une sortie qu'on lit, ou qu'aucune écriture ne remplace à coup sûr, part de sa valeur
            // initiale. Une entrée et sortie part de ce que l'appelant lui donne.
            t.needsInit = !t.inout && (v.liveReads > 0 || !v.surelyWritten);
            // Sortie répétable (0.21) : un tableau, dont l'appel montre les éléments un par un. Une sortie
            // automatique dont on ne connaît pas le type a déjà son erreur ; une autre qui n'est pas un
            // tableau cesse d'être répétable, pour que ses appels ne disent pas une seconde fois la même chose.
            if (t.repeats && !t.type.isArray()) {
                if (isConcrete(t.type)) error(vi.name, v.firstNode, notArrayOutput(v.name));
                t.repeats = false;
                if (!va.iface.repeatedInput()) va.iface.form.clear();
            }
        }
        checkSections(vi, va, vi.diagram, false, false, false);
    }

    // Un membre d'une classe qui hérite (0.44). Son constructeur appelle celui de sa base : par « Méthode parente », une
    // fois, hors de toute structure ; sinon de lui-même, en premier, s'il n'a pas d'entrée (baseConstructor). Une méthode
    // virtuelle ou un destructeur amène ce que demande un objet de sa classe : sa fonction peut porter la table des
    // fonctions virtuelles de la classe, qui désigne les autres.
    void checkMemberInheritance(const Vi& vi, ViAnalysis& va)
    {
        if (!vi.isMember()) return;
        const TypeInfo* t = result_.findType(vi.cls);
        if (!t || !t->isClass) return;
        const auto live = [&](const std::string& key) {
            if (!key.empty() && key != vi.name && !isPureMember(key) &&
                std::find(va.liveCallees.begin(), va.liveCallees.end(), key) == va.liveCallees.end())
                va.liveCallees.push_back(key);
        };
        if (vi.role == kRoleConstructor) {
            std::vector<const Node*> top, all;
            for (const Node& n : vi.diagram.nodes)
                if (n.type == kNodeParent) top.push_back(&n);
            forEachNode(vi.diagram, [&](const Node& n) {
                if (n.type == kNodeParent) all.push_back(&n);
            });
            const std::string base = implicitBaseConstructor(vi);
            if (all.size() > 1 || top.size() != all.size()) {
                for (const Node* n : all)
                    error(vi.name, n->id, "Le constructeur de la classe de base s'exécute une seule fois : un seul « Méthode parente » dans ce diagramme, hors de toute structure.");
            } else if (all.empty() && !base.empty()) {
                const ViInterface& bi = result_.vis[base].iface;
                const TypeInfo* b = result_.findType(project_.vis.at(base).cls);
                if (!bi.inputs.empty() && b && b->constructors.size() > 1)
                    error(vi.name, "", "Le constructeur de « " + vi.cls + " » doit exécuter l'un de ceux de « " + b->name +
                                           " », qui ont tous des entrées : posez-y le bloc « Méthode parente », choisissez-en un dans ses propriétés et câblez ses entrées.");
                else if (!bi.inputs.empty())
                    error(vi.name, "", "Le constructeur de « " + vi.cls + " » doit exécuter celui de « " + project_.vis.at(base).cls +
                                           " », qui a des entrées : posez-y le bloc « Méthode parente » et câblez-les.");
                else {
                    va.baseConstructor = base;
                    live(base);
                }
            }
        }
        if (vi.role == kRoleDestructor || (vi.role == kRoleMethod && !isPureMember(vi.name) && isVirtualMember(vi.name)))
            for (const std::string& key : classNeeds(*t)) live(key);
    }

    // Sections exclusives (0.33). Une tâche ne s'y pose pas : la section l'attendrait à sa fin en tenant son
    // verrou, que la tâche peut attendre elle aussi ; une boucle For aux tours parallèles non plus (0.34).
    // Dans une section qui tient le verrou des variables partagées (common), une attente est signalée : toutes
    // les tâches attendent avec elle pour la moindre lecture d'une variable partagée. Dans une section qui
    // ne tient son verrou lecteurs-écrivain que pour lire (reading, 0.34), une écriture de variable l'est aussi.
    void checkSections(const Vi& vi, const ViAnalysis& va, const Diagram& d, bool inside, bool common, bool reading)
    {
        for (const Node& n : d.nodes) {
            const auto it = va.nodes.find(n.id);
            const bool dead = it != va.nodes.end() && it->second.dead;
            if (inside && !dead && n.type == kNodeTask)
                error(vi.name, n.id, "Une tâche ne se pose pas dans une section exclusive : la section l'attendrait à sa fin en tenant son "
                                     "verrou, que la tâche peut attendre elle aussi. Posez la tâche à côté de la section.");
            if (inside && !dead && isParallel(n))
                error(vi.name, n.id, "Une boucle For aux tours parallèles ne se pose pas dans une section exclusive : la section attendrait "
                                     "la fin de ses tours en tenant son verrou, que les tours peuvent attendre eux aussi. Posez la boucle à "
                                     "côté de la section, ou la section dans la boucle.");
            if (reading && !dead && it != va.nodes.end() && it->second.kind == NodeKind::VarWrite) {
                const auto v = va.vars.find(it->second.var);
                report("warning", vi.name, n.id, "", "",
                       "« " + (v == va.vars.end() ? std::string("Cette variable") : v->second.name) +
                           " » est écrite dans une section qui ne tient son verrou que pour lire : plusieurs tâches peuvent s'y trouver en "
                           "même temps. Réglez la section « pour écrire » dans ses propriétés.");
            }
            if (common && !dead && it != va.nodes.end() && it->second.kind == NodeKind::Block && it->second.block && it->second.block->waits)
                report("warning", vi.name, n.id, "", "",
                       "« " + it->second.block->name + " » peut attendre longtemps dans une section exclusive : tant qu'il attend, toute lecture "
                       "ou écriture d'une variable partagée attend aussi, dans toutes les tâches. Sortez l'attente de la section, ou câblez "
                       "sur la section un verrou à elle.");
            bool ownLock = false;
            if (n.type == kNodeExclusive)
                for (const Wire& w : d.wires) ownLock = ownLock || (w.to.node == n.id && w.to.pin == kPinLock);
            const bool innerInside = inside || n.type == kNodeExclusive;
            const bool innerCommon = n.type == kNodeExclusive ? (common || !ownLock) : (n.type == kNodeTask ? false : common);
            // La section la plus proche décide : pour lire, si elle est réglée ainsi et tient un verrou lecteurs-écrivain.
            bool innerReading = n.type == kNodeTask ? false : reading;
            if (n.type == kNodeExclusive) {
                innerReading = false;
                if (readsOnly(n) && it != va.nodes.end()) {
                    const auto lock = it->second.in.find(kPinLock);
                    innerReading = lock != it->second.in.end() && lock->second.type == Type::RwLock;
                }
            }
            for (const Diagram& f : n.frames) checkSections(vi, va, f, innerInside && n.type != kNodeTask, innerCommon, innerReading);
        }
    }

    // Nature et broches d'un nœud.
    NodeInfo describe(const Vi& vi, const Node& n)
    {
        NodeInfo info;
        info.node = &n;
        if (n.type == kNodeVar) {
            const std::string id = n.props["var"].asString();
            const auto& vars = result_.vis[vi.name].vars;
            const auto it = vars.find(id);
            // Variable introuvable : le nœud garde sa broche (les fils qui y arrivent ne sont pas en
            // cause), mais info.var reste vide.
            const std::string name = it == vars.end() ? std::string() : it->second.name;
            if (it == vars.end()) error(vi.name, n.id, "Cette variable n'existe plus : choisissez-en une autre.");
            else info.var = id;
            if (isWrite(n)) {
                info.kind = NodeKind::VarWrite;
                info.inputs.push_back(makePin("in", name, Type::Any));
            } else {
                info.kind = NodeKind::VarRead;
                info.outputs.push_back(makePin("out", name, Type::Any));
            }
        } else if (n.type == kNodeComment) {
            info.kind = NodeKind::Comment;
        } else if (n.type == kNodeArgCount || n.type == kNodeArgNext || n.type == kNodeArgWrite) {
            describeArgs(vi, info);
        } else if (n.type == kNodeSubVi) {
            info.kind = NodeKind::SubVi;
            info.callee = n.props["vi"].asString();
            if (info.callee.empty()) {
                error(vi.name, n.id, "Ce sous-VI ne désigne aucun VI.");
            } else if (const auto member = project_.vis.find(info.callee); member != project_.vis.end() && member->second.isMember()) {
                error(vi.name, n.id, "« " + member->second.member + " » est " + (member->second.isStatic ? "une méthode de classe" : "un membre") +
                                         " de la classe « " + member->second.cls + " » : il s'exécute par le nœud « Méthode », " +
                                         (member->second.isStatic ? "sans objet" : "sur un objet") + ", et non comme un sous-VI.");
            } else if (!project_.vis.count(info.callee)) {
                error(vi.name, n.id, "Sous-VI introuvable : « " + info.callee + " » n'existe pas dans le projet.");
            } else {
                if (info.callee == vi.name || recursiveCalls_.count({vi.name, info.callee}))
                    error(vi.name, n.id, "Appel récursif : un VI ne peut pas s'appeler lui-même, directement ou non (« " +
                                             info.callee + " »).");
                const ViInterface& ci = result_.vis[info.callee].iface;
                // Un seul nombre d'exemplaires pour l'appel : celui de l'entrée répétable, que suit la sortie
                // répétable, une sortie en face de chaque entrée ; ou celui de la sortie répétable seule.
                const Terminal* carrier = nullptr;
                for (const Terminal& t : ci.inputs)
                    if (t.repeats) carrier = &t;
                const bool paired = carrier != nullptr;
                for (const Terminal& t : ci.outputs)
                    if (t.repeats && !carrier) carrier = &t;
                const int count = carrier ? viRepeatCount(vi, n, *carrier, info.callee, !paired) : 0;
                for (const Terminal& t : ci.inputs) {
                    if (t.repeats) {
                        // Entrée répétable (0.18) : une broche par élément, autant que le nœud en demande ;
                        // non câblée, elle prend l'élément de même rang de la valeur initiale, ou zéro.
                        for (int k = 1; k <= count; ++k) {
                            PinDef p = makePin(repeatedPinId(t.id, k), repeatedPinName(t.name, k), t.type.element());
                            p.hasDefault = true;
                            if (t.def.isArray() && static_cast<std::size_t>(k - 1) < t.def.size()) p.def = t.def.at(static_cast<std::size_t>(k - 1));
                            p.origin = t.id;
                            p.copy = k;
                            p.repeats = true;
                            info.inputs.push_back(p);
                        }
                        continue;
                    }
                    PinDef p = makePin(t.id, t.name, t.type);
                    p.hasDefault = true;   // entrée non câblée : valeur initiale de la variable
                    p.def = t.def;
                    info.inputs.push_back(p);
                }
                for (const Terminal& t : ci.outputs) {
                    if (t.repeats) {
                        // Sortie répétable (0.21) : une broche par élément du tableau que rend le VI, au-delà
                        // de sa taille la valeur nulle du type, comme « Indexer un tableau ».
                        for (int k = 1; k <= count; ++k) {
                            PinDef p = makePin(repeatedPinId(t.id, k), repeatedPinName(t.name, k), t.type.element());
                            p.origin = t.id;
                            p.copy = k;
                            p.repeats = true;
                            info.outputs.push_back(p);
                        }
                        continue;
                    }
                    info.outputs.push_back(makePin(t.id, t.name, t.type));
                }
            }
        } else if (n.type == kNodeCode) {
            info.kind = NodeKind::Code;
            describeCode(vi, info);
        } else if (n.type == kNodeCallSite || n.type == kNodeArgText) {
            describeCallNode(vi, info);
        } else if (n.type == kNodeProp || n.type == kNodeMethod) {
            describeMember(vi, info);
        } else if (n.type == kNodeBundle || n.type == kNodeUnbundle) {
            describeBundle(vi, info);
        } else if (n.type == kNodeNew || n.type == kNodeInvoke || n.type == kNodeDelete || n.type == kNodeSelf) {
            describeClassNode(vi, info);
        } else if (n.type == kNodeObjProp) {
            describeObjProp(vi, info);
        } else if (n.type == kNodeIhmProp) {
            describeIhmProp(vi, info);
        } else if (n.type == kNodeIhmCall) {
            describeIhmCall(vi, info);
        } else if (n.type == kNodeParent) {
            describeParent(vi, info);
        } else if (n.type == kNodeEnum || n.type == kNodeToEnum) {
            describeEnum(vi, info);
        } else if (n.type == kNodeFormat || n.type == kNodePrintf || n.type == kNodeScan) {
            describeFormat(vi, info);
        } else if (n.type == kNodeMacro) {
            describeMacro(vi, info);
        } else if (n.type == kNodeMacroCall) {
            describeMacroCall(vi, info);
        } else if (n.isStructure()) {
            info.kind = n.type == kNodeWhile ? NodeKind::While
                        : n.type == kNodeFor ? NodeKind::For
                        : n.type == kNodeSequence ? NodeKind::Sequence
                        : n.type == kNodeDisable ? NodeKind::Disable
                        : n.type == kNodeTimed ? NodeKind::Timed
                        : n.type == kNodeTry ? NodeKind::Try
                        : n.type == kNodeTask ? NodeKind::Task
                        : n.type == kNodeExclusive ? NodeKind::Exclusive
                        : n.type == kNodeSpecialize ? NodeKind::Specialize
                        : n.type == kNodeEvent ? NodeKind::Event
                        : NodeKind::Case;
            describeStructure(vi, info);
        } else if (const BlockDef* b = project_.blocks.find(n.type)) {
            info.kind = NodeKind::Block;
            info.block = b;
            for (const ParamDef& p : b->params)
                if (p.type == Type::Matrix && !isMatrixValue(n.props.has(p.id) ? n.props[p.id] : p.def))
                    error(vi.name, n.id, "Les lignes de cette matrice n'ont pas toutes la même longueur.");
            // Ce que la fiche écrit d'une entrée (« edit »).
            for (const PinDef& p : b->inputs)
                if (p.edit && n.props.has(p.id) && !n.props[p.id].isNull() && !isWrittenValue(p.type, n.props[p.id]))
                    error(vi.name, n.id, "La valeur écrite pour l'entrée « " + p.name + " » de « " + b->name + " » (" + n.props[p.id].dumpInline() + ") ne convient pas : attendu " +
                                             typeLabel(p.type) + ".", p.id);
            if (!b->represents.empty()) {
                // Une constante dont le type se choisit (0.39) : celui du bloc tant que le nœud n'en dit rien.
                info.represented = b->represents[0];
                if (n.props.has("type")) {
                    const std::string asked = n.props["type"].asString();
                    const Type type = parseType(asked);
                    if (std::find(b->represents.begin(), b->represents.end(), type) == b->represents.end()) {
                        error(vi.name, n.id, "« " + b->name + " » ne peut pas être de type « " + asked + " ».");
                    } else {
                        info.represented = type;
                        // Sa valeur est celle d'un nombre de ce type ; pour un tableau, chacun de ses éléments.
                        const Json& value = n.props.has("value") ? n.props["value"] : b->param("value")->def;
                        if (type.rank > 0 && !value.isArray()) {
                            error(vi.name, n.id, "La valeur de « " + b->name + " » n'est pas un tableau.");
                        } else {
                            const Type element = type.rank > 0 ? type.element() : type;
                            const Json* wrong = nullptr;
                            if (type.rank == 0 && !isValueOf(type, value)) wrong = &value;
                            if (type.rank > 0)
                                for (const Json& e : value.items())
                                    if (!wrong && !isValueOf(element, e)) wrong = &e;
                            if (wrong) error(vi.name, n.id, "La valeur " + wrong->dumpInline() + " n'est pas celle d'un " + typeLabel(element) + ".");
                        }
                    }
                }
            }
            if (b->representsDict) {
                // La constante dictionnaire (0.56) : son type, celui du bloc tant que le nœud n'en dit rien ; ses entrées, des
                // clés de ce type vers des valeurs de ce type.
                info.represented = b->outputs[0].type;
                if (n.props.has("type")) {
                    const std::string asked = n.props["type"].asString();
                    const Type type = parseType(asked);
                    if (!isConstantDict(type))
                        error(vi.name, n.id,
                              "« " + b->name + " » ne peut pas être de type « " + asked +
                                  " » : sa clé est une chaîne ou un entier, ses valeurs des nombres, des booléens ou des chaînes.");
                    else info.represented = type;
                }
                const Json& value = n.props.has("value") ? n.props["value"] : b->param("value")->def;
                if (const std::string fault = dictEntriesFault(info.represented, value, "cette constante"); !fault.empty())
                    error(vi.name, n.id, fault);
            }
            info.inputs = b->inputsFor(n.props);     // le groupe répété, en autant d'exemplaires que le nœud en demande
            info.outputs = b->outputsFor(n.props);
            if (const PinDef* repeated = b->repeated()) {
                if (n.props.has(kPropRepeat)) {
                    const Json& asked = n.props[kPropRepeat];
                    const bool whole = asked.isNumber() && asked.asNumber() == static_cast<double>(asked.asInt(0));
                    if (!whole || asked.asInt(0) < 1 || asked.asInt(0) > repeated->repeatMax) {
                        // Les mots de l'éditeur (blocks.js, inputRange) : un bloc qui nomme ses exemplaires,
                        // ou dont le groupe a plusieurs entrées ou des sorties, parle de son groupe.
                        const int fixed = static_cast<int>(b->fixedInputs());
                        if (fixed + 1 == static_cast<int>(b->inputs.size()) && !b->repeatsOutputs() && !b->raw.has("repeatName"))
                            error(vi.name, n.id, "Le nombre d'entrées de « " + b->name + " » va de " + std::to_string(fixed + 1) + " à " +
                                                     std::to_string(fixed + repeated->repeatMax) + ".");
                        else
                            error(vi.name, n.id, "Le groupe d'entrées de « " + b->name + " » se répète de 1 à " +
                                                     std::to_string(repeated->repeatMax) + " fois.");
                    }
                }
            }
        } else if (startsWith(n.type, "dll.") || startsWith(n.type, "dlllib.")) {
            // Le bloc d'une bibliothèque (0.49) : sa fonction n'est plus cochée, n'est plus dans l'en-tête, ou la bibliothèque
            // n'existe plus.
            const std::string rest = n.type.substr(n.type.find('.') + 1);
            const std::string lib = rest.substr(0, rest.find('.'));
            const std::string fn = rest.find('.') == std::string::npos ? std::string() : rest.substr(rest.find('.') + 1);
            const DllLibrary* found = nullptr;
            for (const auto& l : project_.libraries)
                if (l->def.name == lib) found = l.get();
            const DllFunction* f = found ? found->function(fn) : nullptr;
            if (!found) error(vi.name, n.id, "Le projet n'a pas de bibliothèque « " + lib + " » : ce bloc appelait l'une de ses fonctions.");
            else if (f && f->enabled && !f->ok)
                error(vi.name, n.id, "La fonction « " + fn + " » de la bibliothèque « " + lib + " » ne devient pas un bloc : " + f->why + ".");
            else
                error(vi.name, n.id, "La fonction « " + fn + " » de la bibliothèque « " + lib +
                                         " » n'est pas un bloc : cochez-la sur la page de la bibliothèque, ou voyez ce que son en-tête en dit.");
        } else if (startsWith(n.type, "fn.")) {
            // Une fonction d'un fichier libre (code/) : plus déclarée, ou d'une façon qui n'en fait plus un bloc.
            std::string fn, why;
            for (const char c : n.type.substr(3)) fn += c == '.' ? std::string("::") : std::string(1, c);
            for (const CodeFile& f : project_.codeFiles)
                for (const CodeFunction& d : f.functions)
                    if (d.name == fn && !d.ok && why.empty()) why = "La fonction « " + fn + " », déclarée dans " + kCodeDir + "/" + f.name + ", ne devient pas un bloc : " + d.why + ".";
            error(vi.name, n.id, !why.empty() ? why : "Aucun en-tête du dossier " + std::string(kCodeDir) + "/ ne déclare plus la fonction « " + fn + " ».");
        } else {
            error(vi.name, n.id, "Bloc inconnu : « " + n.type + " ».");
        }
        return info;
    }

    // Sous la forme « liste variable du C » (0.22), l'entrée répétable n'est pas un tableau du VI, ni la
    // sortie répétable : le VI lit l'une et écrit l'autre par les nœuds d'arguments.
    bool refuseListAccess(const Vi& vi, const Node& n, const std::string& varId, const std::string& pin = std::string())
    {
        const ViInterface& iface = result_.vis[vi.name].iface;
        if (iface.form != "c") return false;
        const Terminal* in = iface.repeatedInput();
        const Terminal* out = iface.repeatedOutput();
        if (in && in->id == varId)
            error(vi.name, n.id, "Sous la forme « liste variable du C », « " + in->name + " » ne se lit pas comme un tableau : « Argument suivant » "
                                 "donne ses valeurs une à une, et « Nombre d'arguments » leur nombre.", pin);
        else if (out && out->id == varId)
            error(vi.name, n.id, "Sous la forme « liste variable du C », « " + out->name + " » ne s'écrit pas comme un tableau : « Écrire "
                                 "l'argument suivant » en écrit les éléments un à un, à l'adresse que l'appel a donnée.", pin);
        else
            return false;
        return true;
    }

    // Nœuds d'arguments (0.22) : le nombre de valeurs de l'entrée répétable du VI (ou de ses sorties
    // répétables, s'il n'a qu'elles), la valeur suivante, l'écriture de la sortie suivante. Le type de
    // l'élément d'une sortie automatique se lit à chaque passe de l'analyse.
    void describeArgs(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const ViAnalysis& va = result_.vis[vi.name];
        const Terminal* in = va.iface.repeatedInput();
        const Terminal* out = va.iface.repeatedOutput();
        const auto elementOf = [&](const Terminal* t) {
            const auto it = va.vars.find(t->id);
            return it == va.vars.end() ? Type::Unknown : it->second.type.element();
        };
        if (n.type == kNodeArgCount) {
            info.kind = NodeKind::ArgCount;
            info.outputs.push_back(makePin("out", "nombre", Type::I32));
            const Terminal* t = in ? in : out;
            if (!t)
                error(vi.name, n.id, "« Nombre d'arguments » compte les valeurs de l'entrée répétable du VI, ou ses sorties répétables : "
                                     "ce VI n'en a pas.");
            else if (!in && va.iface.form.empty())
                error(vi.name, n.id, "« Nombre d'arguments » ne connaît pas le nombre de sorties de l'appel : sous la forme tableau, le VI "
                                     "rend un tableau sans le savoir. Choisissez la liste variable du C ou le modèle variadique pour « " +
                                     t->name + " ».");
            else
                info.argVar = t->id;
        } else if (n.type == kNodeArgNext) {
            info.kind = NodeKind::ArgNext;
            info.outputs.push_back(makePin("out", "valeur", in ? elementOf(in) : Type::Unknown));
            if (!in) error(vi.name, n.id, "« Argument suivant » lit l'entrée répétable du VI : ce VI n'en a pas.");
            else info.argVar = in->id;
        } else {
            info.kind = NodeKind::ArgWrite;
            info.inputs.push_back(makePin("in", "valeur", out ? elementOf(out) : Type::Unknown));
            if (!out) error(vi.name, n.id, "« Écrire l'argument suivant » écrit la sortie répétable du VI : ce VI n'en a pas.");
            else info.argVar = out->id;
        }
    }

    // Nœud de propriétés ou de méthode (0.19) : un bloc fait pour lui, d'après ce que le type de valeur
    // offre (classes de la bibliothèque). Son entrée « o » reçoit la valeur ; un nœud de propriétés a une
    // sortie par propriété choisie (props.items), calculée par sa propre expression ; un nœud de méthode,
    // les entrées et les sorties de la méthode (props.method). Il passe ensuite pour un bloc ordinaire :
    // typage, conversions, code.
    void describeMember(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const bool method = n.type == kNodeMethod;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        const std::string asked = n.props["class"].asString();
        const ClassDef* c = project_.blocks.findClass(parseType(asked));
        if (!c) {
            b->id = method ? "method" : "prop";
            b->name = method ? "Méthode" : "Propriétés";
            b->inputs.push_back(makePin("o", "valeur", Type::Any));
            info.inputs = b->inputs;
            error(vi.name, n.id,
                  std::string(method ? "Ce nœud de méthode" : "Ce nœud de propriétés") + " ne désigne aucun type de valeur qui en ait (« " +
                      asked + " ») : une matrice ou un complexe.");
            return;
        }
        b->category = c->category;
        for (const Json& inc : c->raw["includes"].items()) b->includes.push_back(inc.asString());
        b->inputs.push_back(makePin("o", c->noun, c->type));
        if (!method) {
            b->id = "prop";
            b->name = "Propriétés " + c->of;
            std::set<std::string> seen;
            for (const Json& item : n.props["items"].items()) {
                const std::string id = item.asString();
                const MemberDef* m = c->property(id);
                if (!m) {
                    error(vi.name, n.id, "« " + id + " » n'est pas une propriété " + c->of + ".");
                    continue;
                }
                if (!seen.insert(id).second) {
                    error(vi.name, n.id, "La propriété « " + m->name + " » figure deux fois sur ce nœud.");
                    continue;
                }
                PinDef out = m->outputs[0];
                out.id = id;
                out.name = m->name;
                out.expr = m->expr;
                b->outputs.push_back(out);
            }
            if (n.props["items"].size() == 0) error(vi.name, n.id, "Ce nœud de propriétés n'en montre aucune : choisissez-en une.");
        } else {
            const std::string id = n.props["method"].asString();
            const MemberDef* m = c->method(id);
            b->id = "method." + (m ? id : std::string("aucune"));
            b->name = m ? m->name : "Méthode " + c->of;
            if (!m) {
                error(vi.name, n.id,
                      id.empty() ? "Ce nœud de méthode n'en désigne aucune : choisissez-en une."
                                 : "« " + id + " » n'est pas une méthode " + c->of + ".");
            } else {
                for (const PinDef& p : m->inputs) b->inputs.push_back(p);
                b->outputs = m->outputs;
                b->expr = m->expr;
            }
        }
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // Nœuds « Assembler » et « Désassembler » (0.38) : un bloc fait pour eux, d'après un type du projet
    // (props.type) et ceux de ses champs que le nœud montre (props.items, leurs identifiants). « Désassembler »
    // reçoit un cluster et rend chaque champ montré par une sortie, lue sur le membre de la struct.
    // « Assembler » rend un cluster : il part de celui que reçoit l'entrée « à partir de », ou des valeurs
    // initiales du type si rien n'y est câblé, et y range ce que reçoit chaque champ montré. Les broches
    // portent l'identifiant de leur champ : renommer un champ ne défait aucun fil.
    //
    // Un champ montré peut être le champ d'un champ, à toute profondeur (0.40) : son chemin d'identifiants,
    // « f4.f1 », désigne le champ f1 du cluster que porte le champ f4 ; la broche porte ce chemin, et le nom des
    // champs traversés, « limites.min ». « Désassembler » le lit d'un coup ($o.limites.min) ; « Assembler » écrit
    // ce seul membre, le reste du cluster venant de « à partir de ». Il refuse un champ et l'un de ses sous-champs,
    // qu'il écrirait deux fois.
    void describeBundle(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const bool bundle = n.type == kNodeBundle;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->category = "Cluster";
        b->id = n.type;
        b->name = bundle ? "Assembler" : "Désassembler";
        const std::string asked = n.props["type"].asString();
        Type type = parseType(asked);
        const TypeInfo* t = type.base == Base::Cluster && type.rank == 0 ? result_.findType(type) : nullptr;
        // Un objet (0.41) : les nœuds lisent et changent ses attributs, ceux qui sont privés dans les seuls membres de sa
        // classe. « Assembler » change l'objet même, qu'il faut donc lui câbler, et le rend.
        const bool object = t && t->isClass;
        if (object) {
            type = Type::object(type.tag);
            b->category = "Classe";
        }
        if (!t || t->isEnum) {
            // Sans type, le nœud garde l'entrée qui reçoit un cluster : le fil qui y arrive n'est pas en cause.
            b->inputs.push_back(makePin("o", bundle ? "à partir de" : "cluster", Type::Any));
            b->inputs.back().hasDefault = true;
            info.inputs = b->inputs;
            error(vi.name, n.id,
                  asked.empty() ? "Ce nœud ne désigne aucun type : choisissez un type du projet, ou créez-en un dans la page des types."
                  : t           ? "« " + asked + " » est une énumération : « " + b->name + " » est fait pour un cluster."
                                : "Le projet n'a pas de type « " + asked + " » : choisissez-en un autre, ou créez-le dans la page des types.");
            return;
        }
        b->name += " " + t->name;
        struct Shown {
            std::string path;    // l'identifiant de la broche : « f2 », ou « f4.f1 » (0.40)
            std::string name;    // « valeur », « limites.min »
            std::string member;  // les membres C++ traversés : « limites.min »
            Type type;
        };
        std::vector<Shown> shown;
        std::set<std::string> seen;
        for (const Json& item : n.props["items"].items()) {
            const std::string path = item.asString();
            std::string why;
            const std::vector<const FieldInfo*> chain = result_.fieldPath(*t, path, &why);
            if (chain.empty()) {
                error(vi.name, n.id, why);
                continue;
            }
            Shown s{path, "", "", chain.back()->type};
            for (const FieldInfo* f : chain) {
                s.name += (s.name.empty() ? "" : ".") + f->name;
                s.member += (s.member.empty() ? "" : ".") + f->ident;
            }
            if (!seen.insert(path).second) {
                error(vi.name, n.id, std::string(object ? "L'attribut « " : "Le champ « ") + s.name + " » figure deux fois sur ce nœud.");
                continue;
            }
            // Un attribut ou une constante de classe (0.47) n'est pas dans l'objet : « Propriétés » de la classe s'en sert.
            if (object && chain.front()->isStatic) {
                error(vi.name, n.id, "« " + chain.front()->name + " » est " + (chain.front()->isConst ? "une constante" : "un attribut") + " de la classe « " +
                                         chain.front()->owner + " », pas de chaque objet : « Propriétés » de la classe " +
                                         (chain.front()->isConst ? "la lit." : "le lit et l'écrit.") + " Retirez-" + (chain.front()->isConst ? "la" : "le") +
                                         " de ce nœud.");
                continue;
            }
            if (object && !reachable(chain.front()->owner, accessOf(*chain.front()), vi.cls, t->name)) {
                const bool kept = chain.front()->isProtected;
                error(vi.name, n.id, "« " + chain.front()->name + " » est un attribut " + (kept ? "protégé" : "privé") + " de la classe « " + chain.front()->owner +
                                         " » : seuls ses membres" + (kept ? ", et ceux des classes qui en dérivent sur un objet de leur classe," : "") + " " +
                                         (bundle ? "le changent." : "le lisent.") + " Rendez-le public, ou passez par une méthode.");
                continue;
            }
            shown.push_back(s);
        }
        if (!bundle) {
            b->inputs.push_back(makePin("o", t->name, type));
            // Sur un objet, l'objet ressort, en tête : « Détruire » ou un appel se câblent après la lecture.
            if (object) b->outputs.push_back(makePin("out", t->name, type));
            for (const Shown& s : shown) {
                PinDef out = makePin(s.path, s.name, s.type);
                if (!object) out.expr = "$o." + s.member;   // un objet : le générateur l'écrit lui-même (emitObjectFields)
                b->outputs.push_back(out);
            }
            if (shown.empty() && n.props["items"].size() == 0)
                error(vi.name, n.id, object ? "Ce nœud ne montre aucun attribut : choisissez-en un." : "Ce nœud ne montre aucun champ : choisissez-en un.");
        } else if (object) {
            b->inputs.push_back(makePin("o", t->name, type));
            for (const Shown& s : shown) b->inputs.push_back(makePin(s.path, s.name, s.type));
            b->outputs.push_back(makePin("out", t->name, type));
            if (shown.empty() && n.props["items"].size() == 0) error(vi.name, n.id, "Ce nœud ne montre aucun attribut : choisissez-en un.");
        } else {
            // Un champ et l'un de ses sous-champs : « Assembler » écrirait deux fois le second.
            for (const Shown& whole : shown)
                for (const Shown& part : shown)
                    if (part.path.size() > whole.path.size() && part.path.compare(0, whole.path.size() + 1, whole.path + ".") == 0)
                        error(vi.name, n.id, "« " + whole.name + " » et « " + part.name + " » se recouvrent : « Assembler » ne peut pas écrire un champ et l'un de ses sous-champs. Gardez l'un des deux.");
            PinDef from = makePin("o", "à partir de", type);
            from.hasDefault = true;   // rien de câblé : les valeurs initiales du type
            b->inputs.push_back(from);
            for (const Shown& s : shown) b->inputs.push_back(makePin(s.path, s.name, s.type));
            b->outputs.push_back(makePin("out", t->name, type));
            // Ce que fait le nœud ; le générateur l'écrit à sa façon (emitBlock), la déclaration et l'entrée
            // « à partir de » en une ligne. Le chemin d'un sous-champ n'est pas un nom de broche que le gabarit sache
            // lire ($f4.f1) : sa ligne n'est pas écrite ici, le générateur s'en charge seul.
            b->code.emplace_back("$out = $o;");
            for (const Shown& s : shown)
                if (s.path.find('.') == std::string::npos) b->code.emplace_back("$out." + s.member + " = $" + s.path + ";");
        }
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // Le nœud « Propriétés » d'un objet (0.42), comme le Property Node de LabVIEW : l'objet, puis une ligne par attribut,
    // lue ou écrite, dans l'ordre de props.items (« f2 » se lit, « =f2 » s'écrit). Dans un membre de sa classe, tout
    // attribut se lit et s'écrit tel quel ; ailleurs, un attribut public de même, un attribut privé par ses accesseurs :
    // son getter pour le lire, son setter pour l'écrire. L'objet ressort, en tête, pour enchaîner. Une lecture rend la
    // sortie qui porte l'identifiant de l'attribut ; une écriture prend l'entrée qui porte « = » et cet identifiant.
    void describeObjProp(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->category = "Classe";
        b->id = n.type;
        b->name = "Propriétés";
        const std::string asked = n.props["type"].asString();
        const TypeInfo* t = isTypeName(asked) ? result_.findType(asked) : nullptr;
        if (!t || !t->isClass) {
            b->inputs.push_back(makePin("o", "objet", Type::Any));
            b->inputs.back().hasDefault = true;
            info.inputs = b->inputs;
            error(vi.name, n.id,
                  asked.empty() ? "Ce nœud ne désigne aucune classe : câblez-lui un objet, ou choisissez sa classe."
                  : t           ? "« " + asked + " » n'est pas une classe : ce nœud est fait pour une classe du projet."
                                : "Le projet n'a pas de classe « " + asked + " » : choisissez-en une autre, ou créez-la dans la page des types.");
            return;
        }
        // « Propriétés » de la classe (0.47) : ses attributs et ses constantes de classe, sans objet à câbler.
        const bool classWide = n.props[kPropStatic].asBool(false);
        b->name += classWide ? " de la classe " + t->name : " " + t->name;
        const Type object = Type::object(typeTag(t->name));
        if (t->isInterface) error(vi.name, n.id, "« " + t->name + " » est une interface : elle n'a pas d'attribut. Choisissez la classe de l'objet.");
        if (!classWide) {
            b->inputs.push_back(makePin("o", t->name, object));
            b->outputs.push_back(makePin("out", t->name, object));
        }
        std::set<std::string> seen;
        for (const Json& item : n.props["items"].items()) {
            const std::string s = item.asString();
            const bool write = !s.empty() && s[0] == '=';
            const std::string id = write ? s.substr(1) : s;
            const FieldInfo* f = result_.classField(*t, id);   // un attribut hérité : « t1/f2 » (0.44)
            if (!f) {
                error(vi.name, n.id, "Ce nœud montre un attribut que la classe « " + t->name + " » n'a pas, ou n'a plus (« " + id + " ») : retirez-le du nœud.");
                continue;
            }
            if (!seen.insert(s).second) {
                error(vi.name, n.id, "L'attribut « " + f->name + " » est " + (write ? "écrit" : "lu") + " deux fois par ce nœud : retirez l'une des deux lignes.");
                continue;
            }
            // Un attribut de classe, une constante de classe (0.47) : sur « Propriétés » de la classe seulement, sans accesseur ;
            // il se nomme d'ici comme un membre de classe du C++ (reachable, sans l'objet par lequel on y accède). Une
            // constante se lit et ne s'écrit pas.
            if (classWide != f->isStatic) {
                error(vi.name, n.id, classWide ? "« " + f->name + " » est un attribut de chaque objet de la classe « " + f->owner +
                                                     " » : « Propriétés » sur un objet le lit. Dans la fiche de ce nœud, choisissez « Sur : un objet »."
                                               : "« " + f->name + " » est " + (f->isConst ? "une constante" : "un attribut") + " de la classe « " + f->owner +
                                                     " », un seul pour tous ses objets : « Propriétés » de la classe " + (f->isConst ? "la" : "le") +
                                                     " lit, sans objet. Dans la fiche de ce nœud, choisissez « Sur : la classe ».");
            } else if (classWide) {
                if (write && f->isConst)
                    error(vi.name, n.id, "« " + f->name + " » est une constante de la classe « " + f->owner + " » : elle se lit, sans s'écrire.");
                else if (vi.cls != f->owner && !reachable(f->owner, accessOf(*f), vi.cls, vi.cls))
                    error(vi.name, n.id, "« " + f->name + " » est " + (f->isConst ? "une constante " : "un attribut de classe ") +
                                             (f->isProtected ? "protégé" : "privé") + (f->isConst ? "e" : "") + " de « " + f->owner + " » : seuls ses membres" +
                                             (f->isProtected ? ", et ceux des classes qui en dérivent," : "") + " " + (f->isConst ? "la" : "le") +
                                             " lisent" + (f->isConst ? "." : " et l'écrivent.") + " Rendez-" + (f->isConst ? "la" : "le") + " public" +
                                             (f->isConst ? "ue." : "."));
            }
            // Hors des membres de la classe qui le déclare, la ligne passe par l'accesseur de l'attribut dès qu'il en a un, même
            // public (0.43) ; sans accesseur, un attribut qui se nomme d'ici (reachable : public, ou protégé dans une classe
            // dérivée, 0.44) se lit et s'écrit directement, un autre met le nœud en erreur. Un accesseur qui ne convient pas
            // aussi ; la broche reste, pour que le fil qui y arrive ou en part ne soit pas en cause.
            const std::string& via = write ? f->setter : f->getter;
            if (!f->isStatic && !classWide && vi.cls != f->owner && (!reachable(f->owner, accessOf(*f), vi.cls, t->name) || !via.empty())) {
                const std::string word = asciiIdent(f->name);
                const std::string key = via.empty() ? std::string() : memberKey(f->owner, via);
                const ViInterface* ci = key.empty() ? nullptr : &result_.vis[key].iface;
                const Terminal* term = !ci ? nullptr : write ? (ci->inputs.empty() ? nullptr : &ci->inputs[0]) : (ci->outputs.empty() ? nullptr : &ci->outputs[0]);
                if (via.empty()) {
                    error(vi.name, n.id,
                          "« " + f->name + " » est un attribut " + (f->isProtected ? "protégé" : "privé") + " de la classe « " + f->owner + " » : " +
                              (f->isProtected ? "hors de ses membres et de ceux des classes qui en dérivent (sur un objet de leur classe), il "
                                              : "hors de ses membres, il ") +
                              (write ? "s'écrit par son setter, une méthode publique comme « set_" + word + " », qui le reçoit sur sa seule entrée et n'a pas de sortie."
                                     : "se lit par son getter, une méthode publique comme « get_" + word + " », sans entrée, qui le rend sur sa seule sortie.") +
                              " Ajoutez-la, ou rendez l'attribut public.");
                } else if (term && isConcrete(term->type) && term->type != f->type) {
                    error(vi.name, n.id,
                          std::string(write ? "L'entrée du setter « " : "La sortie du getter « ") + via + " » de la classe « " + f->owner + " » est de type " +
                              typeLabel(term->type) + ", l'attribut « " + f->name + " » de type " + typeLabel(f->type) + " : donnez-lui le type de l'attribut.");
                } else if (key == vi.name || recursiveCalls_.count({vi.name, key})) {
                    error(vi.name, n.id, "Appel récursif : « " + via + " » se sert de ce nœud, qui l'appelle pour " + (write ? "écrire" : "lire") + " « " + f->name + " ».");
                }
            }
            if (write) b->inputs.push_back(makePin(s, f->name, f->type));
            else b->outputs.push_back(makePin(id, f->name, f->type));
        }
        if (n.props["items"].size() == 0) error(vi.name, n.id, "Ce nœud ne montre aucun attribut : choisissez-en un.");
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // Les nœuds de l'IHM : « Propriétés » et « Méthode » d'un élément, plus bas. Chacun est décrit par un bloc fait pour lui.
    static std::shared_ptr<BlockDef> ihmBlock(NodeInfo& info)
    {
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->category = "IHM";
        b->id = info.node->type;
        return b;
    }

    static bool ihmAims(const Node& n)
    {
        const char* const sorts[] = {kIhmPropVar, kIhmPropGlobal, kIhmPropElement, kIhmPropDecor};
        return n.props[kIhmPropWired].asBool(false) || std::any_of(std::begin(sorts), std::end(sorts), [&](const char* sort) { return !n.props[sort].asString().empty(); });
    }

    // Un tel nœud dont l'élément arrive sur un fil (format 54) : une entrée de plus, la première, qui prend son ID. Elle doit
    // être câblée. La sorte d'élément qu'on y attend est l'une de celles de la table.
    void ihmWired(const Vi& vi, const Node& n, BlockDef& b)
    {
        if (!n.props[kIhmPropWired].asBool(false)) return;
        b.inputs.push_back(makePin(kPinIhmId, "ID", Type::String));
        const std::string kind = n.props[kIhmPropKind].asString();
        if (!kind.empty() && ihmKeys(kind).empty())
            error(vi.name, n.id, "Ce nœud attend une sorte d'élément qu'une IHM n'a pas (« " + kind + " ») : choisissez-en une autre dans sa fiche.");
    }

    // L'élément que vise un tel nœud, comme son nom le dit après « Propriétés » (« de « pas » », « du décor « Titre » »).
    // Une cible qui n'existe pas, ou plus, est une erreur du nœud. Celle qui arrive sur un fil n'est connue qu'à l'exécution.
    std::string ihmTarget(const Vi& vi, const Node& n)
    {
        if (n.props[kIhmPropWired].asBool(false)) return " de l'élément reçu";
        const std::string var = n.props[kIhmPropVar].asString();
        const std::string global = n.props[kIhmPropGlobal].asString();
        const std::string element = n.props[kIhmPropElement].asString();
        const std::string decor = n.props[kIhmPropDecor].asString();
        const std::string choose = " Choisissez la cible de ce nœud dans sa fiche, ou supprimez-le.";
        if (!var.empty()) {
            if (const Variable* v = vi.findVariable(var)) return " de « " + v->name + " »";
            error(vi.name, n.id, "Ce nœud vise une variable que le VI n'a pas, ou n'a plus (« " + var + " »)." + choose);
        } else if (!global.empty()) {
            const auto g = std::find_if(project_.globals.begin(), project_.globals.end(), [&](const Variable& x) { return x.id == global; });
            if (g != project_.globals.end()) return " de « " + g->name + " »";
            error(vi.name, n.id, "Ce nœud vise une variable globale que le projet n'a pas, ou n'a plus (« " + global + " »)." + choose);
        } else if (!element.empty()) {
            // Le projet a une vue dessinée : elle a cet élément, ou le nœud est en erreur. Sans vue dessinée, le nœud ne fait
            // rien, et checkIhmProps le dit.
            if (project_.hasView() && !project_.isLibrary() && project_.view.drawn() &&
                std::none_of(project_.view.items.begin(), project_.view.items.end(), [&](const ViewItem& item) { return item.id == element; }))
                error(vi.name, n.id, "La vue web « " + project_.view.name + " » n'a pas, ou n'a plus, d'élément « " + element + " »." + choose +
                                         " Ou redonnez cet ID à l'élément, dans l'éditeur de la vue.");
            return " de l'élément « " + element + " »";
        } else if (!decor.empty()) {
            const auto d = std::find_if(vi.panel.begin(), vi.panel.end(), [&](const PanelItem& item) { return item.var.empty() && item.global.empty() && item.id == decor; });
            if (d != vi.panel.end()) return " du décor « " + faceDecorSaid(vi, decor) + " »";
            error(vi.name, n.id, "Le décor que vise ce nœud n'est pas, ou n'est plus, sur la face-avant de ce VI." + choose);
        } else {
            error(vi.name, n.id, "Ce nœud ne vise aucun élément de l'IHM : choisissez sa cible dans sa fiche — une variable que l'IHM montre, un élément "
                                 "de la vue web, un décor de la face-avant, un élément reçu sur un fil" + std::string(n.type == kNodeIhmCall ? ", la fenêtre." : "."));
        }
        return std::string();
    }

    // Le nœud « Propriétés » d'un élément de l'IHM (format 47), à la façon du nœud de propriétés d'un contrôle de LabVIEW.
    // Sa cible, l'une de cinq : une variable du VI (« var ») ou une variable globale du projet (« global ») — tous les
    // éléments qui la montrent —, un élément de la vue web dessinée du projet par son nom (« element »), un décor de la
    // face-avant du VI (« decor »), l'élément dont l'ID arrive sur un fil (« wired », format 54). Puis une ligne par réglage,
    // lu ou écrit, dans l'ordre de props.items (« max » se lit, « =max » s'écrit) : une lecture rend la sortie qui porte
    // l'identifiant du réglage, une écriture prend l'entrée qui porte « = » et cet identifiant.
    //
    // Les réglages sont ceux de la table des éléments (ihmKey, view.h), et leur type sur un fil ne dépend pas de l'élément :
    // les broches sont typées sans savoir quelle IHM montrera la cible. Ici, ce qui met le nœud en erreur ; ce qu'aucune IHM
    // ne montre et le réglage qu'aucun élément visé n'a sont des avertissements, dits une fois tous les VI analysés
    // (checkIhmProps, view.cpp). Le nœud n'a pas de broche d'ordre : sans fil entre eux, deux nœuds s'exécutent de gauche à
    // droite.
    void describeIhmProp(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const std::shared_ptr<BlockDef> b = ihmBlock(info);
        b->name = "Propriétés" + ihmTarget(vi, n);
        ihmWired(vi, n, *b);
        std::set<std::string> seen;
        for (const Json& item : n.props["items"].items()) {
            const std::string s = item.asString();
            const bool write = !s.empty() && s[0] == '=';
            const std::string id = write ? s.substr(1) : s;
            IhmKey key;
            if (!ihmKey(id, key)) {
                error(vi.name, n.id, "Ce nœud montre un réglage que les éléments d'une IHM n'ont pas, ou qui ne se lit pas depuis un diagramme (« " + id +
                                         " ») : retirez cette ligne.");
                continue;
            }
            if (!seen.insert(s).second) {
                error(vi.name, n.id, "« " + key.name + " » est " + (write ? "écrit" : "lu") + " deux fois par ce nœud : retirez l'une des deux lignes.");
                continue;
            }
            // Un réglage fixé quand la fenêtre se dessine : la broche reste, pour que le fil qui y arrive ne soit pas en cause.
            if (write && !key.writable)
                error(vi.name, n.id, "« " + key.name + " » se lit, sans s'écrire : ce réglage est fixé quand la fenêtre se dessine. Passez cette ligne en "
                                     "lecture, ou retirez-la.");
            PinDef p = makePin(write ? s : id, key.name, key.type);
            if (write) {
                p.values = key.values;   // un choix, une couleur : ce que l'éditeur propose à la constante qu'on y câble
                b->inputs.push_back(p);
            } else {
                b->outputs.push_back(p);
            }
        }
        // Sans cible, il n'y a pas encore de réglage à choisir : une faute suffit.
        if (ihmAims(n) && n.props["items"].size() == 0) error(vi.name, n.id, "Ce nœud ne montre aucun réglage : choisissez-en un dans sa fiche.");
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // Le nœud « Méthode » d'un élément de l'IHM (format 52), à la façon de l'Invoke Node d'un contrôle de LabVIEW : il fait
    // faire quelque chose à ce qu'il vise, l'une des cinq cibles de « Propriétés » ou la fenêtre du programme (« window »).
    // La méthode (« method ») est l'une de celles de la table des éléments (ihmMethod, view.h) ; ses entrées sont les
    // broches du nœud, chacune avec une valeur d'office. Il n'a pas de sortie, ni de broche d'ordre. Ici, ce qui le met en
    // erreur ; ce qu'aucune IHM ne montre et la méthode qu'aucun élément visé n'a sont des avertissements (checkIhmProps).
    void describeIhmCall(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const std::shared_ptr<BlockDef> b = ihmBlock(info);
        const bool window = n.props[kIhmCallWindow].asBool(false);
        const std::string of = window ? std::string(" de la fenêtre") : ihmTarget(vi, n);
        const std::string id = n.props[kIhmCallMethod].asString();
        const std::string choose = " Choisissez une autre méthode dans sa fiche, ou une autre cible.";
        IhmMethod method;
        const bool known = ihmMethod(id, method);
        b->name = "Méthode" + (known ? " « " + method.name + " »" : std::string()) + of;
        if (!known) {
            // Sans cible, il n'y a pas encore de méthode à choisir : une faute suffit.
            if (!id.empty()) error(vi.name, n.id, "Ce nœud appelle une méthode que les éléments d'une IHM n'ont pas (« " + id + " »)." + choose);
            else if (window || ihmAims(n)) error(vi.name, n.id, "Ce nœud n'appelle aucune méthode : choisissez-en une dans sa fiche.");
        } else if (window && !ihmForWindow(method)) {
            error(vi.name, n.id, "« " + method.name + " » est une méthode d'un élément de l'IHM, et ce nœud vise la fenêtre." + choose);
        }
        ihmWired(vi, n, *b);
        for (const IhmMethod::Input& input : method.inputs) {
            PinDef p = makePin(input.id, input.name, input.type);
            p.hasDefault = true;
            p.def = input.init;
            b->inputs.push_back(p);
        }
        info.inputs = b->inputs;
    }

    // Les nœuds d'une classe du projet (0.41), chacun décrit par un bloc fait pour lui ; le générateur les écrit à sa
    // façon (emitClassNode). Leur fil porte une référence à un objet.
    //   « Cet objet » (self) : sa sortie, l'objet sur lequel s'exécute le membre de la classe où il est posé ;
    //   « Instancier » (new) : les entrées du constructeur de la classe, s'il en a un ; sa sortie, l'objet neuf ;
    //   « Méthode » (invoke) : l'objet, puis les entrées de la méthode ; l'objet ressort, au-dessus des sorties de la
    //   méthode, pour enchaîner les appels ;
    //   « Détruire » (delete) : l'objet ; aucune sortie.
    void describeClassNode(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->category = "Classe";
        b->id = n.type;
        b->name = n.type == kNodeSelf ? "Cet objet" : n.type == kNodeNew ? "Instancier" : n.type == kNodeInvoke ? "Méthode" : "Détruire";
        const std::string asked = n.props["type"].asString();
        const TypeInfo* t = isTypeName(asked) ? result_.findType(asked) : nullptr;
        const bool takesObject = n.type == kNodeInvoke || n.type == kNodeDelete;
        if (!t || !t->isClass) {
            // Sans classe, le nœud garde l'entrée qui reçoit l'objet : le fil qui y arrive n'est pas en cause.
            if (takesObject) {
                b->inputs.push_back(makePin("o", "objet", Type::Any));
                b->inputs.back().hasDefault = true;
            }
            info.inputs = b->inputs;
            error(vi.name, n.id,
                  asked.empty() ? "Ce nœud ne désigne aucune classe : choisissez-en une, ou créez-la dans la page des types."
                  : t           ? "« " + asked + " » n'est pas une classe : ce nœud est fait pour une classe du projet."
                                : "Le projet n'a pas de classe « " + asked + " » : choisissez-en une autre, ou créez-la dans la page des types.");
            return;
        }
        const Type object = Type::object(typeTag(t->name));
        const auto terminals = [&](const ViInterface& ci, bool inputs) {
            for (const Terminal& term : inputs ? ci.inputs : ci.outputs) {
                PinDef p = makePin(term.id, term.name, term.type);
                if (inputs) {
                    p.hasDefault = true;   // non câblée : la valeur initiale de la variable
                    p.def = term.def;
                    b->inputs.push_back(p);
                } else {
                    b->outputs.push_back(p);
                }
            }
        };
        if (n.type == kNodeSelf) {
            if (vi.cls != t->name)
                error(vi.name, n.id, vi.isMember() ? "« Cet objet » est ici un objet « " + vi.cls + " » : choisissez cette classe."
                                                   : "« Cet objet » ne sert que dans un membre de la classe « " + t->name +
                                                         " » : c'est l'objet sur lequel il s'exécute.");
            else if (vi.isStatic)   // une méthode de classe (0.47)
                error(vi.name, n.id, "« " + vi.member + " » est une méthode de classe : elle s'exécute sans objet, « Cet objet » n'y désigne rien. "
                                     "Recevez l'objet sur une entrée, ou faites-en une méthode de l'objet.");
            b->outputs.push_back(makePin("out", t->name, object));
        } else if (n.type == kNodeDelete) {
            b->name += " " + t->name;
            b->inputs.push_back(makePin("o", t->name, object));
            info.callee = t->destructor;
            if (t->isSingleton)   // 0.47
                error(vi.name, n.id, "« " + t->name + " » est à instance unique : son objet ne se détruit pas, il vit jusqu'à la fin du programme.");
        } else if (n.type == kNodeNew && t->isSingleton) {
            // Une classe à instance unique (0.47) : « Instancier » rend son objet, le même à chaque fois, que son constructeur, sans
            // entrée (checkClassMembers), crée à son premier usage.
            b->name = "Instance " + t->name;
            const std::vector<std::string>* ctors = constructorsFor(*t);
            if (ctors) info.callee = ctors->front();
            if (!info.callee.empty() && (info.callee == vi.name || recursiveCalls_.count({vi.name, info.callee})))
                error(vi.name, n.id, "Appel récursif : le constructeur de « " + t->name + " » crée son instance unique ; il ne peut pas s'en servir, "
                                     "directement ou non.");
            b->outputs.push_back(makePin("out", t->name, object));
        } else if (n.type == kNodeNew) {
            b->name += " " + t->name;
            // Le constructeur de la classe, ou celui de l'ancêtre le plus proche qui en a un (0.44) : ses entrées. Depuis la
            // 0.45, celui que le nœud choisit parmi eux (props.ctor), le premier par défaut.
            const std::vector<std::string>* ctors = constructorsFor(*t);
            const std::string ctor = chosenConstructor(ctors, &n);
            if (!ctor.empty() && result_.vis.count(ctor)) terminals(result_.vis[ctor].iface, true);
            b->outputs.push_back(makePin("out", t->name, object));
            info.callee = ctor;
            if (ctors && ctor.empty()) {
                std::string cls, member;
                splitMemberKey(ctors->front(), cls, member);
                error(vi.name, n.id, "« " + cls + " » n'a pas de constructeur « " + n.props[kPropCtor].asString() +
                                         " » : choisissez-en un autre dans les propriétés du nœud.");
            } else if (t->isInterface) {
                error(vi.name, n.id, "« " + t->name + " » est une interface : elle ne s'instancie pas. Instanciez une classe qui l'implémente.");
            } else if (t->isAbstract) {
                std::vector<std::string> names;
                for (const std::string& key : t->missing) {
                    std::string cls, member;
                    splitMemberKey(key, cls, member);
                    if (names.size() < 3) names.push_back("« " + member + " »" + (cls == t->name ? "" : " (de « " + cls + " »)"));
                }
                const bool one = t->missing.size() == 1;
                error(vi.name, n.id, "La classe « " + t->name + " » est abstraite : " + join(names, ", ") + (t->missing.size() > 3 ? "…" : "") +
                                         (one ? " est virtuelle pure, et rien ne la redéfinit." : " sont virtuelles pures, et rien ne les redéfinit.") +
                                         " Instanciez une classe dérivée qui " + (one ? "la" : "les") + " redéfinit, ou redéfinissez-" +
                                         (one ? "la" : "les") + " dans « " + t->name + " ».");
            }
        } else {
            const std::string method = n.props["method"].asString();
            // La méthode de la classe, ou celle d'un ancêtre ou d'une interface (0.44).
            const std::string found = findMember(*t, method);
            const std::string key = found.empty() ? memberKey(t->name, method) : found;
            const auto it = project_.vis.find(key);
            // Le titre du nœud dans l'éditeur : « Capteur : mesurer », et le commentaire de son code (0.42) ; le nom de la
            // fonction pour une surcharge (0.45).
            b->name = method.empty() ? "Méthode " + t->name : t->name + " : " + (it == project_.vis.end() ? method : it->second.function());
            // Une méthode de classe (0.47) : sans objet, ni à câbler, ni à rendre ; elle se nomme d'ici comme un membre de classe
            // du C++, sans l'objet par lequel on y accède.
            const bool classWide = it != project_.vis.end() && it->second.role == kRoleMethod && it->second.isStatic;
            const std::string via = classWide ? vi.cls : t->name;
            if (!classWide) b->inputs.push_back(makePin("o", t->name, object));
            bool ok = false;
            if (method.empty())
                error(vi.name, n.id, "Ce nœud n'appelle aucune méthode : choisissez-en une de la classe « " + t->name + " ».");
            else if (it == project_.vis.end())
                error(vi.name, n.id, "La classe « " + t->name + " » n'a pas de méthode « " + method + " » : choisissez-en une autre.");
            else if (it->second.role != kRoleMethod)
                error(vi.name, n.id, "« " + method + " » est le " + (it->second.role == kRoleConstructor ? "constructeur" : "destructeur") +
                                         " de la classe « " + t->name + " » : « " +
                                         (it->second.role == kRoleConstructor ? "Instancier" : "Détruire") + " » l'exécute.");
            else if (it->second.isOperator())
                error(vi.name, n.id, "« " + method + " » définit l'opérateur " + it->second.op + " de la classe « " + it->second.cls + " » : c'est le bloc « " +
                                         operatorBlockName(it->second.op) + " » qui l'applique à ses objets, pas « Méthode ».");
            else if (it->second.isPrivate && !reachable(it->second.cls, Reach::Private, vi.cls, via))
                error(vi.name, n.id, "« " + method + " » est une méthode privée de la classe « " + it->second.cls +
                                         " » : seuls ses membres l'appellent. Rendez-la publique, ou appelez-en une autre.");
            else if (it->second.isProtected && !reachable(it->second.cls, Reach::Protected, vi.cls, via))
                error(vi.name, n.id, "« " + method + " » est une méthode protégée de la classe « " + it->second.cls +
                                         " » : seuls ses membres, et ceux des classes qui en dérivent sur un objet de leur classe, l'appellent. "
                                         "Rendez-la publique, ou appelez-en une autre.");
            else if (key == vi.name || recursiveCalls_.count({vi.name, key}) || calledBack(vi.name, key))
                error(vi.name, n.id, "Appel récursif : une méthode ne peut pas s'appeler elle-même, directement ou non (« " + method + " »).");
            else ok = true;
            if (ok) terminals(result_.vis[key].iface, true);
            if (!classWide) b->outputs.push_back(makePin("out", t->name, object));
            if (ok) {
                terminals(result_.vis[key].iface, false);
                info.callee = key;
            }
        }
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // Un appel de la méthode key, dont une redéfinition est en cours d'analyse quand le VI from l'appelle (0.44) : un appel
    // par la classe de base peut l'exécuter, et revenir ainsi à from.
    bool calledBack(const std::string& from, const std::string& key) const
    {
        for (const std::string& other : overridersOf(key))
            if (other == from || recursiveCalls_.count({from, other})) return true;
        return false;
    }

    // « Méthode parente » (0.44), comme le nœud Call Parent Method de LabVIEW : dans une méthode d'une classe dérivée qui en
    // redéfinit une, il exécute celle de la classe de base, avec ses entrées et ses sorties ; dans un constructeur, celui
    // de la classe de base (parentMember). Pas d'objet à câbler : c'est celui sur lequel le membre s'exécute.
    //   Capteur::mesurer(brut_n3, mesure_p1);
    void describeParent(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->category = "Classe";
        b->id = n.type;
        b->name = "Méthode parente";
        info.inputs = b->inputs;
        info.outputs = b->outputs;
        const TypeInfo* t = vi.isMember() ? result_.findType(vi.cls) : nullptr;
        if (!t || !t->isClass) {
            error(vi.name, n.id, "« Méthode parente » ne sert que dans un membre d'une classe dérivée : il y exécute ce membre tel que la classe de base le définit.");
            return;
        }
        if (t->base.empty()) {
            error(vi.name, n.id, "La classe « " + t->name + " » n'hérite d'aucune classe : « Méthode parente » n'a rien à exécuter. "
                                 "Choisissez sa classe de base dans la page des types.");
            return;
        }
        if (vi.role == kRoleDestructor) {
            error(vi.name, n.id, "Le destructeur de la classe de base s'exécute de lui-même, après celui-ci : « Méthode parente » n'a pas sa place ici.");
            return;
        }
        if (vi.isStatic) {   // 0.47
            error(vi.name, n.id, "« " + vi.member + " » est une méthode de classe : elle ne redéfinit rien, « Méthode parente » n'a rien à exécuter.");
            return;
        }
        const std::string key = parentMember(vi, &n);
        if (key.empty()) {
            if (vi.role == kRoleConstructor && constructorsFor(*t, true))
                error(vi.name, n.id, "« " + project_.vis.at(constructorsFor(*t, true)->front()).cls + " » n'a pas de constructeur « " +
                                         n.props[kPropCtor].asString() + " » : choisissez-en un autre dans les propriétés du nœud.");
            else if (vi.role == kRoleConstructor)
                error(vi.name, n.id, "Aucun ancêtre de « " + t->name + " » n'a de constructeur : « Méthode parente » n'a rien à exécuter.");
            else if (const auto i = std::find_if(t->allInterfaces.begin(), t->allInterfaces.end(),
                                                 [&](const std::string& c) { return project_.vis.count(memberKey(c, vi.member)) > 0; });
                     i != t->allInterfaces.end())
                error(vi.name, n.id, "« " + vi.member + " » est déclarée par l'interface « " + *i +
                                         " » : elle n'y a pas de code, « Méthode parente » n'a rien à exécuter.");
            else
                error(vi.name, n.id, "« " + vi.member + " » ne redéfinit aucune méthode d'un ancêtre de « " + t->name +
                                         " » : « Méthode parente » n'a rien à exécuter.");
            return;
        }
        const Vi& parent = project_.vis.at(key);
        b->name = parent.cls + " : " + (parent.role == kRoleMethod ? parent.function() : parent.member);
        if (parent.role == kRoleMethod && isPureMember(key)) {
            error(vi.name, n.id, "« " + parent.member + " » est virtuelle pure dans « " + parent.cls + " » : elle n'a pas de code à exécuter.");
            return;
        }
        if (parent.role == kRoleMethod && parent.isPrivate) {
            error(vi.name, n.id, "« " + parent.member + " » est privée dans « " + parent.cls + " » : une classe dérivée ne l'exécute pas. "
                                 "Rendez-la protégée ou publique.");
            return;
        }
        if (recursiveCalls_.count({vi.name, key})) {
            error(vi.name, n.id, "Appel récursif : « " + parent.member + " » de « " + parent.cls + " » revient à ce membre.");
            return;
        }
        for (const Terminal& term : result_.vis[key].iface.inputs) {
            PinDef p = makePin(term.id, term.name, term.type);
            p.hasDefault = true;   // non câblée : la valeur initiale de la variable
            p.def = term.def;
            b->inputs.push_back(p);
        }
        for (const Terminal& term : result_.vis[key].iface.outputs) b->outputs.push_back(makePin(term.id, term.name, term.type));
        info.callee = key;
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // Les deux nœuds d'une énumération du projet (0.39), chacun décrit par un bloc fait pour lui.
    //
    // La constante (« enum ») : aucune entrée, une sortie, l'énumérateur que dit le nœud (props.value, l'identifiant
    // de la valeur ; la première de l'énumération à défaut), recopié chez ceux qui s'en servent :
    //   flt::Etat::Marche
    //
    // « Vers l'énumération » (« toenum ») : d'un entier, la valeur qui le vaut ; d'une chaîne, la valeur de ce nom.
    // Ce qui n'est ni l'un ni l'autre donne la valeur de repli, la première de l'énumération si rien n'y est câblé,
    // et la sortie « connue ? » le dit, comme « trouvé ? » pour la lecture d'un fichier INI :
    //   toenum_n4_out = flt::from_value(flrt::enum_key(code), flt::Etat::Arret, toenum_n4_found);
    void describeEnum(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const bool constant = n.type == kNodeEnum;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->category = "Énumération";
        b->id = n.type;
        b->name = constant ? "Constante" : "Vers l'énumération";
        const std::string asked = n.props["type"].asString();
        const TypeInfo* t = isTypeName(asked) ? result_.findType(asked) : nullptr;
        if (!t || !t->isEnum) {
            if (!constant) {
                b->inputs.push_back(makePin("x", "valeur", Type::Any));
                b->inputs.back().own = true;
            }
            info.inputs = b->inputs;
            error(vi.name, n.id,
                  asked.empty() ? "Ce nœud ne désigne aucune énumération : choisissez-en une, ou créez-la dans la page des types."
                  : t           ? "« " + asked + " » est un cluster : ce nœud est fait pour une énumération."
                                : "Le projet n'a pas d'énumération « " + asked + " » : choisissez-en une autre, ou créez-la dans la page des types.");
            return;
        }
        const Type type = Type::enumeration(typeTag(t->name));
        b->name += " " + t->name;
        const std::string scope = "flt::" + t->ident + "::";
        if (constant) {
            const ValueInfo* value = t->values.empty() ? nullptr : &t->values[0];
            if (n.props.has("value")) {
                const std::string id = n.props["value"].asString();
                value = t->value(id);
                if (!value)
                    error(vi.name, n.id, "Cette constante vaut une valeur que l'énumération « " + t->name + " » n'a pas, ou n'a plus (« " + id +
                                             " ») : choisissez-en une autre dans ses propriétés.");
            }
            b->outputs.push_back(makePin("out", t->name, type));
            b->expr = value ? scope + value->ident : cppType(type) + "{}";
            b->isInline = true;
        } else {
            PinDef x = makePin("x", "valeur", Type::Any);
            x.own = true;   // un entier de n'importe quel type, ou une chaîne : typeBlock le vérifie
            b->inputs.push_back(x);
            PinDef fallback = makePin("fallback", "à défaut", type);
            fallback.hasDefault = true;   // rien de câblé : la première valeur de l'énumération
            if (!t->values.empty()) fallback.def = Json(t->values[0].ident);
            b->inputs.push_back(fallback);
            b->outputs.push_back(makePin("out", t->name, type));
            b->outputs.push_back(makePin("found", "connue ?", Type::Bool));
            b->code.emplace_back("$out = flt::from_value(flrt::enum_key($x), $fallback, $found);");
        }
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // Nœuds de format (0.24) : un bloc fait d'après leur format, une broche par conversion, du type qu'elle
    // demande. Un format faux est signalé ; les conversions lues avant la faute gardent leurs broches, et
    // leurs fils, le temps de le corriger. Le gabarit appelle le runtime (fl_text.h) : flrt::format,
    // flrt::print_format ou flrt::scan, avec le format en littéral, déjà vérifié.
    void describeFormat(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const bool scan = n.type == kNodeScan;
        const bool print = n.type == kNodePrintf;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->id = n.type;
        b->name = scan ? "Lire selon un format" : print ? "Afficher selon un format" : "Formater";
        b->category = print ? "Console" : "Chaîne";
        b->includes.push_back("\"fl_text.h\"");
        ParsedFormat f;
        std::string err;
        if (!parseFormat(n.props["format"].asString(), scan, f, err))
            error(vi.name, n.id, "Le format de « " + b->name + " » n'est pas valable : " + err + ".");
        // Une conversion écrite deux fois porte son rang dans le nom de sa broche : « %d (1) », « %d (2) ».
        std::map<std::string, int> seen, total;
        for (const FormatConv& c : f.convs)
            if (c.assign) ++total[c.spec];
        std::vector<std::string> args;
        int k = 0;
        for (const FormatConv& c : f.convs) {
            if (!c.assign) continue;
            ++k;
            const std::string id = "v" + std::to_string(k);
            const std::string name = total[c.spec] > 1 ? c.spec + " (" + std::to_string(++seen[c.spec]) + ")" : c.spec;
            PinDef p = makePin(id, name, c.type);
            if (scan) {
                b->outputs.push_back(p);
                args.push_back("$" + id);
            } else {
                b->inputs.push_back(p);
                // %c reçoit le code d'un caractère, écrit en UTF-8 ; %u, %o, %x et %X attendent un non signé.
                args.push_back(c.letter == 'c' ? "flrt::char_of($" + id + ")"
                               : std::string("uoxX").find(c.letter) != std::string::npos ? "static_cast<uint32_t>($" + id + ")"
                                                                                       : "$" + id);
            }
        }
        // Le littéral passe dans un gabarit, où « $ » s'écrit « $$ ».
        const auto literal = [](const std::string& text) {
            std::string out;
            for (const char ch : cppStringLiteral(text)) {
                if (ch == '$') out += '$';
                out += ch;
            }
            return out;
        };
        std::string plain;   // sans conversion : le texte, « %% » réduit
        for (std::size_t i = 0; i < f.text.size(); ++i) {
            plain += f.text[i];
            if (f.text[i] == '%' && i + 1 < f.text.size() && f.text[i + 1] == '%') ++i;
        }
        std::string tail;
        for (const std::string& a : args) tail += ", " + a;
        if (scan) {
            b->inputs.insert(b->inputs.begin(), makePin("s", "texte", Type::String));
            b->outputs.push_back(makePin("n", "lus", Type::I32));
            b->outputs.push_back(makePin("rest", "reste", Type::String));
            b->code.emplace_back("$n = flrt::scan($s, " + literal(f.text) + ", $rest" + tail + ");");
        } else if (print) {
            b->code.emplace_back(args.empty() ? "flrt::write_text(" + literal(plain) + ");"
                                              : "flrt::print_format(" + literal(f.text) + tail + ");");
        } else {
            b->outputs.push_back(makePin("out", "chaîne", Type::String));
            b->expr = args.empty() ? "std::string(" + literal(plain) + ")" : "flrt::format(" + literal(f.text) + tail + ")";
        }
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // Valeur d'une macro (0.25) : un bloc fait pour elle, une sortie du type de sa valeur, que le code lit par
    // le nom de la macro, entre parenthèses : une valeur comme « 4 + 4 » reste un tout. La macro est celle du
    // VI, à défaut celle du projet ; désactivée, sans valeur ou d'une valeur qui n'est pas un littéral, elle
    // ne se lit pas.
    void describeMacro(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->id = "macro";
        b->category = "Constantes";
        const std::string name = n.props["name"].asString();
        b->name = name.empty() ? "Valeur d'une macro" : "Valeur de " + name;
        Type type = Type::Unknown;
        const MacroDef* def = name.empty() ? nullptr : macroInBothModes(vi, n, name);
        if (name.empty()) {
            error(vi.name, n.id, "Ce nœud ne désigne aucune macro : choisissez-en une dans ses propriétés.");
        } else if (!def) {
            // Dit par macroInBothModes.
        } else if (def->function) {
            error(vi.name, n.id, "« " + name + " » est une macro-fonction : elle s'appelle, par le bloc « Appeler une macro », elle ne se lit pas.");
        } else if (trim(def->value).empty()) {
            error(vi.name, n.id, "La macro « " + name + " » n'a pas de valeur : elle se teste (defined), elle ne se lit pas.");
        } else {
            // La valeur peut changer avec le mode Débogage, pas son type : le fil qui en part n'en a qu'un.
            const auto& worlds = viWorlds_[vi.name];
            type = macroValueType(worlds.first.at(name).value, worlds.first);
            const Type other = macroValueType(worlds.second.at(name).value, worlds.second);
            if (type == Type::Unknown || other == Type::Unknown) {
                const std::string& bad = type == Type::Unknown ? worlds.first.at(name).value : worlds.second.at(name).value;
                error(vi.name, n.id, "La valeur de la macro « " + name + " » (« " + bad +
                                         " ») n'est ni un nombre, ni une chaîne, ni un booléen : elle ne se lit pas dans le diagramme.");
                type = Type::Unknown;
            } else if (type != other) {
                error(vi.name, n.id, "La macro « " + name + " » n'a pas le même type de valeur avec et sans le mode Débogage (" + typeLabel(type) +
                                         ", " + typeLabel(other) + ") : le fil qui en part n'en a qu'un.");
                type = Type::Unknown;
            }
        }
        b->outputs.push_back(makePin("out", name.empty() ? "valeur" : name, type));
        // Recopiée chez les blocs qui la lisent, comme une constante ; entre parenthèses, pour qu'une
        // valeur comme « 4 + 2 » ne se mêle pas à l'expression qui l'emploie.
        b->isInline = true;
        if (type != Type::Unknown) b->expr = type == Type::String ? "std::string(" + name + ")" : "(" + name + ")";
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // La macro « name », vue par le VI au bout de ses macros (0.28) : définie avec et sans FL_DEBUG, celle
    // de la lecture sans. Sinon nul, et l'erreur est dite : inconnue, désactivée, dans une branche jamais
    // compilée, ou dans un seul des deux modes.
    const MacroDef* macroInBothModes(const Vi& vi, const Node& n, const std::string& name)
    {
        const auto& worlds = viWorlds_[vi.name];
        const auto a = worlds.first.find(name);
        const auto b = worlds.second.find(name);
        const bool inA = a != worlds.first.end() && !a->second.predefined;
        const bool inB = b != worlds.second.end() && !b->second.predefined;
        if (inA && inB) return &a->second;
        if (inA || inB) {
            error(vi.name, n.id, "La macro « " + name + " » n'est définie " + (inA ? "que hors du mode Débogage" : "qu'en mode Débogage") +
                                     " : dans l'autre mode, ce bloc ne compilerait pas. Définissez-la dans les deux branches de sa condition.");
            return nullptr;
        }
        bool inactive = false, written = false;
        for (const std::vector<Macro>* list : {&project_.macros, &vi.macros}) {
            for (const Macro& m : *list) {
                if (!m.isDefine() || m.name != name) continue;
                written = true;
                inactive = inactive || !m.active;
            }
        }
        if (inactive) error(vi.name, n.id, "La macro « " + name + " » est désactivée : elle n'est pas définie, et ne se lit donc pas.");
        else if (written) error(vi.name, n.id, "La macro « " + name + " » n'est définie que dans une branche qui n'est pas compilée (#if, #ifdef…).");
        else error(vi.name, n.id, "La macro « " + name + " » n'existe ni sur la page des macros du projet, ni dans ce VI.");
        return nullptr;
    }

    // Appeler une macro (0.28) : une macro-fonction, vue comme un bloc. Une entrée par paramètre nommé
    // (a1, a2…), autant d'entrées que le nœud en demande pour « ... » (v, v2…, props.repeat, 0 à 16) ;
    // chacune reçoit ce qu'on lui câble. Ce que rend l'appel, la macro le dit (macroResult) : rien, et le
    // bloc est une instruction, « NOM(a, b); » ; le type de la première entrée, ou un type donné, et le
    // bloc a une sortie, « const double v = NOM(a, b); ».
    void describeMacroCall(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        auto b = std::make_shared<BlockDef>();
        info.kind = NodeKind::Block;
        info.own = b;
        info.block = b.get();
        b->library = "core";
        b->category = "Constantes";
        b->macroArgs = true;
        const std::string name = n.props["name"].asString();
        std::string lower = asciiIdent(name);
        for (char& c : lower)
            if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
        b->id = lower.empty() ? std::string("macrocall") : "macrocall." + lower;
        b->name = name.empty() ? "Appeler une macro" : name;
        const MacroDef* def = name.empty() ? nullptr : macroInBothModes(vi, n, name);
        if (name.empty()) error(vi.name, n.id, "Ce nœud n'appelle aucune macro : choisissez-en une dans ses propriétés.");
        if (def && !def->function) {
            error(vi.name, n.id, "La macro « " + name + " » ne prend pas de paramètres : elle se lit par le bloc « Valeur d'une macro », elle ne s'appelle pas.");
            def = nullptr;
        }
        if (def) {
            const MacroDef& other = viWorlds_[vi.name].second.at(name);
            if (other.params != def->params || macroResult(other) != macroResult(*def)) {
                error(vi.name, n.id, "La macro « " + name + " » n'a pas les mêmes paramètres, ou ne rend pas la même chose, avec et sans le mode Débogage : un seul bloc ne peut l'appeler dans les deux.");
                def = nullptr;
            }
        }
        if (!def) {
            info.inputs = b->inputs;
            info.outputs = b->outputs;
            return;
        }
        const std::string result = macroResult(*def);
        std::vector<std::string> args;
        for (std::size_t k = 0; k < def->params.size(); ++k) {
            if (def->params[k] == "...") break;
            PinDef pin = makePin("a" + std::to_string(k + 1), def->params[k], Type::Any);
            pin.own = !(k == 0 && result == "first");   // la première entrée donne son type à la sortie
            b->inputs.push_back(pin);
            args.push_back("$" + pin.id);
        }
        if (def->params.size() && def->params.back() == "...") {
            int count = 1;
            if (n.props.has(kPropRepeat)) {
                const Json& asked = n.props[kPropRepeat];
                const bool whole = asked.isNumber() && asked.asNumber() == static_cast<double>(asked.asInt(0));
                if (!whole || asked.asInt(0) < 0 || asked.asInt(0) > kDefaultMaxRepeat)
                    error(vi.name, n.id, "Les arguments de « ... » de « " + name + " » vont de 0 à " + std::to_string(kDefaultMaxRepeat) + ".");
                else count = asked.asInt(0);
            }
            for (int k = 1; k <= count; ++k) {
                PinDef pin = makePin(repeatedPinId("v", k), repeatedPinName("…1", k), Type::Any);
                pin.own = true;
                b->inputs.push_back(pin);
                args.push_back("$" + pin.id);
            }
        }
        const std::string call = name + "(" + join(args, ", ") + ")";
        if (result == "none") {
            b->code.emplace_back(call + ";");
        } else if (result == "first" && b->inputs.empty()) {
            error(vi.name, n.id, "La macro « " + name + " » rend le type de sa première entrée, mais n'en a aucune.");
        } else {
            const Type declared = parseType(result);
            b->outputs.push_back(makePin("out", "résultat", result == "first" ? Type::Any : isNamed(declared) ? Type::Unknown : declared));
            b->expr = call;
        }
        info.inputs = b->inputs;
        info.outputs = b->outputs;
    }

    // Broches d'un nœud de code C++ : celles qu'il déclare. Le nom d'une broche est celui de la variable
    // que le texte emploie : il lui faut la forme d'un nom C++, et ne ressembler à aucun autre du nœud.
    void describeCode(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        std::set<std::string> ids, names;
        const auto read = [&](const char* key, std::vector<PinDef>& list) {
            for (const Json& pj : n.props[key].items()) {
                const std::string id = pj["id"].asString();
                const std::string name = pj["name"].asString();
                if (id.empty() || !ids.insert(id).second) {
                    error(vi.name, n.id, "Une broche de ce nœud de code n'a pas d'identifiant qui lui soit propre.");
                    continue;
                }
                Type type = typeOf(pj["type"].asString());
                if (const std::string missing = missingNamed(type); !missing.empty()) {
                    error(vi.name, n.id, "La broche « " + name + " » de ce nœud de code est d'un type que le projet n'a pas : « " + missing + " ».", id);
                    type = Type::F64;
                }
                list.push_back(makePin(id, name, isConcrete(type) ? type : Type::Unknown));
                if (!isConcrete(type))
                    error(vi.name, n.id, "La broche « " + name + " » de ce nœud de code n'a pas de type de donnée.", id);
                if (!isPlainIdent(name))
                    error(vi.name, n.id,
                          "« " + name + " » ne peut pas nommer une broche de code C++ : il faut des lettres sans accent, des "
                          "chiffres ou « _ », sans chiffre en tête.",
                          id);
                else if (isCppReserved(name))
                    error(vi.name, n.id,
                          "« " + name + " » ne peut pas nommer une broche de code C++ : c'est un mot du langage, ou un nom que des "
                          "en-têtes courants redéfinissent.",
                          id);
                else if (!names.insert(name).second)
                    error(vi.name, n.id, "Deux broches de ce nœud de code portent le nom « " + name + " ».", id);
            }
        };
        read(kCodeInputs, info.inputs);
        read(kCodeOutputs, info.outputs);

        std::string text = n.props[kCodeText].asString();
        text.erase(std::remove(text.begin(), text.end(), '\r'), text.end());
        int line = 0;
        const std::string fault = codeTextFault(text, line);
        if (!fault.empty()) {
            error(vi.name, n.id, fault);
            result_.diagnostics.back().line = line;
        }
    }

    // Broches d'une structure, sur ses deux faces. Le type d'un tunnel se détermine à l'analyse.
    void describeStructure(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const bool isLoop = fl::isLoop(info.kind);
        const std::string what = structureName(info.kind);
        if (info.kind == NodeKind::For) {
            info.inputs.push_back(makePin(kPinCount, "N", Type::I32));
            info.innerSources.push_back(makePin(kPinCount, "N", Type::I32));
        }
        if (info.kind == NodeKind::Case) {
            info.caseKind = caseKindOf(n);
            Type selector = info.caseKind == CaseKind::Bool ? Type::Bool : (info.caseKind == CaseKind::Int ? Type::I32 : Type::String);
            if (info.caseKind == CaseKind::Enum) {
                // Une énumération du projet (0.39) ; si le projet ne l'a pas, checkCases le dit, et le sélecteur
                // reste sans type : le fil qui y arrive n'est pas en cause.
                const std::string asked = n.props["type"].asString();
                const TypeInfo* t = isTypeName(asked) ? result_.findType(asked) : nullptr;
                selector = t && t->isEnum ? Type::enumeration(typeTag(t->name)) : Type::Unknown;
            }
            info.inputs.push_back(makePin(kPinSelector, "sélecteur", selector));
        }
        // Tâche (0.33) : le jeton d'arrêt qu'elle prend, sur son bord gauche. Non câblée, la tâche prend celui
        // du fil d'exécution qui la lance, s'il en a un.
        if (info.kind == NodeKind::Task) info.inputs.push_back(makePin(kPinToken, "jeton d'arrêt", Type::Stop));
        // Section exclusive (0.33) : le verrou ou le sémaphore qu'elle tient. Non câblée, celui des variables partagées.
        if (info.kind == NodeKind::Exclusive) info.inputs.push_back(makePin(kPinLock, "verrou", Type::Mutex));
        if (isLoop) info.innerSources.push_back(makePin(kPinIndex, "i", Type::I32));
        if (info.kind == NodeKind::While) info.innerSinks.push_back(makePin(kPinStop, "condition d'arrêt", Type::Bool));
        if (info.kind == NodeKind::Timed) {
            // Tout se câble à l'intérieur : ce que la boucle donne au début de chaque tour, et ce qu'elle
            // relit à la fin de chacun, pour que la période ou le nombre de tours puissent changer en route.
            info.innerSources.push_back(makePin(kPinElapsed, "temps écoulé (ms)", Type::F64));
            info.innerSources.push_back(makePin(kPinLate, "en retard", Type::Bool));
            info.innerSinks.push_back(makePin(kPinPeriod, "période (ms)", Type::F64));
            info.innerSinks.push_back(makePin(kPinTurns, "nombre de tours (N)", Type::I32));
            info.innerSinks.push_back(makePin(kPinReset, "remise à zéro", Type::Bool));
            info.innerSinks.push_back(makePin(kPinStop, "condition d'arrêt", Type::Bool));
        }
        // Structure d'événements (format 46) : son délai, sur son bord gauche ; dans chaque cadre, ce qu'il apprend de
        // l'événement. La valeur et celle d'avant ont le type des commandes du cadre (checkEvents, typeStructure).
        if (info.kind == NodeKind::Event) {
            info.inputs.push_back(makePin(kPinTimeout, "délai (ms)", Type::I32));
            info.innerSources.push_back(makePin(kPinEventSource, "source de l'événement", Type::String));
            info.innerSources.push_back(makePin(kPinEventValue, "valeur", Type::Unknown));
            info.innerSources.push_back(makePin(kPinEventBefore, "valeur d'avant", Type::Unknown));
            info.innerSources.push_back(makePin(kPinEventTime, "instant (ms)", Type::I32));
            // Un geste (format 51) : lequel, l'endroit d'un clic, la touche.
            info.innerSources.push_back(makePin(kPinEventWhat, "événement", Type::String));
            info.innerSources.push_back(makePin(kPinEventX, "x", Type::I32));
            info.innerSources.push_back(makePin(kPinEventY, "y", Type::I32));
            info.innerSources.push_back(makePin(kPinEventKey, "touche", Type::String));
            // Dans un tableur, dans un arbre (format 53) : la case, le nom de sa colonne ou celui de la branche.
            info.innerSources.push_back(makePin(kPinEventRow, "ligne", Type::I32));
            info.innerSources.push_back(makePin(kPinEventCol, "colonne", Type::I32));
            info.innerSources.push_back(makePin(kPinEventName, "nom", Type::String));
        }
        if (info.kind == NodeKind::Try) {
            info.innerSources.push_back(makePin(kPinErrorCode, "code de l'erreur", Type::I32));
            info.innerSources.push_back(makePin(kPinErrorMessage, "message de l'erreur", Type::String));
            info.innerSinks.push_back(makePin(kPinRethrow, "relancer", Type::Bool));
            // Un cadre « En cas d'erreur » vide n'attrape rien : l'erreur poursuit son chemin.
            info.catches = n.frames.size() > kTryCatch && hasContent(n.frames[kTryCatch]);
        }

        bool misplaced = false;
        for (const Tunnel& t : n.tunnels) {
            if (t.indexing && !isLoop && !misplaced) {
                error(vi.name, n.id, "Un tunnel de " + what + " est indexé : l'indexation n'a de sens que sur une boucle.", t.id);
                misplaced = true;
            }
            if (t.kind == "in") {
                info.inputs.push_back(makePin(t.id, "tunnel d'entrée", Type::Any));
                info.innerSources.push_back(makePin(t.id, "tunnel d'entrée", Type::Any));
            } else if (t.kind == "out") {
                info.innerSinks.push_back(makePin(t.id, "tunnel de sortie", Type::Any));
                info.outputs.push_back(makePin(t.id, "tunnel de sortie", Type::Any));
            } else if (t.kind == "pass") {
                // Passage : un cadre d'une séquence y câble une valeur, les cadres suivants la lisent.
                // Il n'a pas de face extérieure.
                if (info.kind != NodeKind::Sequence) {
                    error(vi.name, n.id, "Un passage d'un cadre à l'autre n'a de sens que sur une séquence.", t.id);
                } else {
                    info.innerSinks.push_back(makePin(t.id, "passage entre cadres", Type::Any));
                    info.innerSources.push_back(makePin(t.id, "passage entre cadres", Type::Any));
                }
            } else if (!isLoop) {
                error(vi.name, n.id, "Un registre à décalage n'a de sens que sur une boucle.", t.id);
            } else {
                // Un registre sur une variable garde sa broche de valeur initiale : un fil qui y arrive
                // quand même (fichier écrit à la main) est signalé, plutôt que de disparaître.
                info.inputs.push_back(makePin(t.id, "registre à décalage", Type::Any));
                info.innerSources.push_back(makePin(t.id, "registre à décalage", Type::Any));
                info.innerSinks.push_back(makePin(t.id, "registre à décalage", Type::Any));
                info.outputs.push_back(makePin(t.id, "registre à décalage", Type::Any));
                if (!t.var.empty()) info.registerVars[t.id] = t.var;
            }
        }
        info.innerIn.assign(n.frames.size(), {});
        info.innerReads.assign(n.frames.size(), {});
        info.frameOrder.assign(n.frames.size(), {});
        // Désactivation : le cadre Actif (0) ou le cadre Inactif (1) ; les deux quand le mode de build en décide.
        info.frameLive.assign(n.frames.size(), 1);
        if (info.kind == NodeKind::Disable && n.frames.size() == 2) {
            const std::string state = disableState(n);
            if (state == kDisableOn) info.frameLive[1] = 0;
            else if (state == kDisableOff) info.frameLive[0] = 0;
            // Selon une condition (0.25) : les deux cadres comptent, comme selon le mode Débogage ; la valeur
            // de la condition, avec les macros du projet et du VI, dit à l'éditeur lequel il hachure.
            if (state == kDisableMacro) {
                const std::string condition = n.props["condition"].asString();
                const auto& worlds = viWorlds_[vi.name];
                bool plain = false, debug = false;
                std::string err;
                if (!evalCondition(condition, worlds.first, plain, err)) {
                    error(vi.name, n.id, trim(condition).empty() ? "Cette désactivation « selon une condition » n'a pas de condition : écrivez-la dans ses propriétés (defined(SIMULATION), NB_VOIES > 4…)."
                                                              : "La condition de cette désactivation ne se lit pas : " + err + ".");
                } else if (!evalCondition(condition, worlds.second, debug, err)) {
                    error(vi.name, n.id, "La condition de cette désactivation ne se lit pas en mode Débogage (avec FL_DEBUG) : " + err + ".");
                } else {
                    result_.vis[vi.name].conditions[n.id] = {plain, debug};
                }
            }
        }
        if (info.kind == NodeKind::Specialize) describeSpecialize(vi, info);
    }

    // --- La structure de spécialisation (0.57) ---

    // Un cadre accepte des sortes de types (specializeKinds) ou des types (« f64 », « Mesure[] »). Le type que nomme le texte d'un cadre, s'il n'est pas une sorte : une valeur, que T pourrait être ; Unknown sinon.
    Type specializeType(const std::string& text) const
    {
        const Type t = typeOf(text);
        // Un nom de type doit être celui d'un type du projet : parseType fait un cluster de tout nom bien écrit.
        return isConcrete(t) && isValueBase(t.base) && missingNamed(t).empty() ? t : Type::Unknown;
    }

    bool specializeKnown(const std::string& text) const
    {
        for (const auto& k : specializeKinds())
            if (k.first == text) return true;
        return specializeType(text) != Type::Unknown;
    }

    // Le texte d'un cadre accepte-t-il le type t ?
    bool specializeMatches(const std::string& text, Type t) const
    {
        const bool plain = t.rank == 0;
        if (text == "int") return plain && isIntegerBase(t.base);
        if (text == "signed") return plain && isSignedBase(t.base);
        if (text == "unsigned") return plain && isIntegerBase(t.base) && !isSignedBase(t.base);
        if (text == "float") return plain && isFloatBase(t.base);
        if (text == "number") return plain && isRealBase(t.base);
        if (text == "complex") return plain && t.base == Base::Complex;
        if (text == "bool") return plain && t.base == Base::Bool;
        if (text == "string") return plain && t.base == Base::String;
        if (text == "enum") return plain && t.base == Base::Enum;
        if (text == "cluster") return plain && t.base == Base::Cluster;
        if (text == "array") return t.rank > 0;
        if (text == "dict") return isDict(t);
        if (text == "image") return plain && t.base == Base::Image;
        if (text == "sound") return plain && t.base == Base::Sound;
        if (text == "matrix") return plain && t.base == Base::Matrix;
        const Type exact = specializeType(text);
        return exact != Type::Unknown && typeId(exact) == typeId(t);
    }

    // Chaque cadre accepte des sortes de types ou des types, ou est le cadre par défaut ; un seul l'est. Dans l'analyse d'une
    // instance du VI générique, T choisit le premier cadre qui l'accepte, ou à défaut le cadre par défaut : lui seul compte,
    // les autres sont écartés comme le cadre écarté d'une désactivation. Dans l'analyse du VI lui-même, T inconnu, tous
    // comptent, sans que rien n'y soit vérifié (typeStructure) : chaque instance vérifie le sien.
    void describeSpecialize(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const ViAnalysis& va = result_.vis[vi.name];
        std::size_t defaults = 0;
        for (std::size_t f = 0; f < n.frames.size(); ++f) {
            const Diagram& frame = n.frames[f];
            defaults += frame.isDefault ? 1 : 0;
            if (!frame.values.isNull() && !frame.values.isArray())
                error(vi.name, n.id, "Les types du cadre " + std::to_string(f + 1) + " de la structure de spécialisation ne sont pas une liste.");
            for (const Json& v : frame.values.items()) {
                const std::string text = v.isString() ? v.asString() : v.dumpInline();
                if (!v.isString() || !specializeKnown(text))
                    error(vi.name, n.id,
                          "« " + text + " », dans le cadre " + std::to_string(f + 1) +
                              " de la structure de spécialisation, n'est ni une sorte de type (entier, flottant, chaîne, tableau…) ni un "
                              "type de valeur que le projet connaît (f64, string, Mesure…).");
            }
            // Un cadre dont un type est faux le dit déjà : « aucun type » ne vaut que pour un cadre qui n'en nomme aucun.
            if (!frame.isDefault && !(frame.values.isArray() && frame.values.size() > 0))
                error(vi.name, n.id,
                      "Le cadre " + std::to_string(f + 1) + " de la structure de spécialisation n'accepte aucun type, et n'est pas le cadre par "
                      "défaut : il ne servirait jamais. Choisissez ses types dans les propriétés de la structure.");
        }
        if (defaults > 1) error(vi.name, n.id, "La structure de spécialisation a plusieurs cadres par défaut : un seul peut l'être.");
        if (!va.iface.generic) {
            error(vi.name, n.id,
                  "La structure de spécialisation choisit son cadre selon le type T d'un VI générique : ce VI ne l'est pas. Donnez à l'une "
                  "de ses entrées le type « Valeur générique (T) » ou « Nombre générique (T) ».");
            return;
        }
        if (va.param.base == Base::Unknown) return;
        int chosen = -1, fallback = -1;
        for (std::size_t f = 0; f < n.frames.size() && chosen < 0; ++f) {
            const Diagram& frame = n.frames[f];
            if (frame.isDefault && fallback < 0) fallback = static_cast<int>(f);
            for (const Json& v : frame.values.items())
                if (v.isString() && specializeMatches(v.asString(), va.param)) chosen = static_cast<int>(f);
        }
        if (chosen < 0) chosen = fallback;
        info.chosen = chosen;
        for (std::size_t f = 0; f < n.frames.size(); ++f) info.frameLive[f] = static_cast<int>(f) == chosen ? 1 : 0;
        if (chosen < 0)
            error(vi.name, n.id,
                  "Aucun cadre de la structure de spécialisation n'accepte T = " + typeLabel(va.param) +
                      " : ajoutez-lui un cadre pour ce type, ou un cadre par défaut.");
    }

    // Analyse un diagramme : celui du VI (owner nul) ou le cadre « frame » de la structure « owner ».
    // Renvoie ses nœuds dans l'ordre d'exécution.
    std::vector<std::string> analyzeDiagram(const Vi& vi, ViAnalysis& va, const Diagram& d, NodeInfo* owner, std::size_t frame)
    {
        Scope scope;
        scope.owner = owner;
        const std::string ownerId = owner ? owner->node->id : std::string();

        // 1. Nature et broches de chaque nœud.
        std::map<std::string, const Node*> local;
        for (const Node& n : d.nodes) {
            va.nodes[n.id] = describe(vi, n);
            va.nodes[n.id].dead = deadDepth_ > 0;
            local[n.id] = &n;
        }

        // 2. Fils : extrémités dans ce diagramme, broches existantes, une seule source par destination.
        //    Dans un cadre, l'identifiant de la structure propriétaire désigne sa face intérieure.
        std::vector<const Wire*> edges;   // fils entre deux nœuds du diagramme : ils ordonnent l'exécution
        for (const Wire& w : d.wires) {
            const bool fromOwner = scope.owns(w.from.node);
            const bool toOwner = scope.owns(w.to.node);
            const bool fromHere = fromOwner || local.count(w.from.node);
            const bool toHere = toOwner || local.count(w.to.node);
            if (!fromHere || !toHere) {
                const std::string& lost = fromHere ? w.to.node : w.from.node;
                const std::string where = toHere ? w.to.node : (fromHere ? w.from.node : ownerId);
                error(vi.name, where,
                      viNodeIds_.count(lost)
                          ? "Fil relié à un bloc situé dans un autre cadre : pour traverser le bord d'une structure, un fil passe par un tunnel."
                          : "Fil relié à un bloc qui n'existe plus.",
                      "", w.id);
                continue;
            }
            NodeInfo& src = fromOwner ? *owner : va.nodes[w.from.node];
            NodeInfo& dst = toOwner ? *owner : va.nodes[w.to.node];
            const PinDef* op = findPin(fromOwner ? src.innerSources : src.outputs, w.from.pin);
            const PinDef* ip = findPin(toOwner ? dst.innerSinks : dst.inputs, w.to.pin);
            if (!op) {
                error(vi.name, w.from.node, "Fil relié à une sortie qui n'existe pas (ou plus) sur ce bloc.", w.from.pin, w.id);
                continue;
            }
            if (!ip) {
                error(vi.name, w.to.node, "Fil relié à une entrée qui n'existe pas (ou plus) sur ce bloc.", w.to.pin, w.id);
                continue;
            }
            const std::string key = w.to.node + "\n" + w.to.pin;
            if (scope.incoming.count(key)) {
                error(vi.name, w.to.node, "Plusieurs fils arrivent sur l'entrée « " + ip->name + " ».", w.to.pin, w.id);
                continue;
            }
            scope.incoming[key] = &w;
            (fromOwner ? src.innerUsed : src.usedOut).insert(w.from.pin);
            if (fromOwner && frame < src.innerReads.size()) src.innerReads[frame].insert(w.from.pin);
            if (!fromOwner && !toOwner) edges.push_back(&w);
        }

        // 3. Ordre d'exécution : tri topologique, de gauche à droite puis de haut en bas à égalité. Une
        //    tâche (0.29) passe devant tout ce qui est prêt en même temps qu'elle : elle part dès que ce
        //    qu'elle reçoit est prêt, et le reste du diagramme s'exécute pendant qu'elle tourne.
        std::vector<std::string> order;
        std::map<std::string, int> indegree;
        std::map<std::string, std::vector<std::string>> successors;
        for (const Node& n : d.nodes) indegree[n.id] = 0;
        for (const Wire* w : edges) {
            successors[w->from.node].push_back(w->to.node);
            ++indegree[w->to.node];
        }
        const auto rankKey = [](const Node& n) { return std::make_tuple(n.type == kNodeTask ? 0 : 1, n.x, n.y, n.id); };
        std::set<std::tuple<int, double, double, std::string>> ready;
        for (const Node& n : d.nodes)
            if (indegree[n.id] == 0) ready.insert(rankKey(n));
        while (!ready.empty()) {
            const std::string id = std::get<3>(*ready.begin());
            ready.erase(ready.begin());
            order.push_back(id);
            for (const std::string& next : successors[id]) {
                if (--indegree[next] == 0) ready.insert(rankKey(*local[next]));
            }
        }
        if (order.size() != d.nodes.size()) reportCycles(vi, d, order, edges);
        // Rang d'exécution, pour l'éditeur et pour le générateur. Un commentaire ne s'exécute pas : il n'en a pas.
        int rank = 0;
        for (const std::string& id : order)
            if (va.nodes[id].kind != NodeKind::Comment) va.sequence[id] = ++rank;

        // 4. Types, dans l'ordre d'exécution. Une structure analyse ses cadres à ce moment-là.
        for (const std::string& id : order) typeNode(vi, va, va.nodes[id], scope);

        // 5. Ce qui arrive sur la face intérieure de la structure propriétaire, pour ce cadre.
        if (owner) {
            std::map<std::string, InputInfo>& sinks = owner->innerIn[frame];
            for (const PinDef& pin : owner->innerSinks) sinks[pin.id] = connectionOf(va, ownerId, pin, scope);
        }
        return order;
    }

    // Signale les nœuds réellement pris dans une boucle (et non ceux qui en dépendent seulement).
    void reportCycles(const Vi& vi, const Diagram& d, const std::vector<std::string>& order, const std::vector<const Wire*>& edges)
    {
        std::set<std::string> rest;
        for (const Node& n : d.nodes) rest.insert(n.id);
        for (const std::string& id : order) rest.erase(id);
        bool changed = true;
        while (changed) {
            changed = false;
            for (auto it = rest.begin(); it != rest.end();) {
                bool feedsRest = false;
                for (const Wire* w : edges)
                    if (w->from.node == *it && rest.count(w->to.node)) feedsRest = true;
                if (!feedsRest) {
                    it = rest.erase(it);
                    changed = true;
                } else {
                    ++it;
                }
            }
        }
        for (const std::string& id : rest)
            error(vi.name, id, "Boucle de câblage : ce bloc dépend de son propre résultat. Le flot de données ne peut pas reboucler.");
    }

    Type sourceTypeOf(const ViAnalysis& va, const Endpoint& e, const Scope& scope) const
    {
        if (scope.owns(e.node)) {
            const auto it = scope.owner->innerOut.find(e.pin);
            return it == scope.owner->innerOut.end() ? Type::Unknown : it->second;
        }
        const auto nit = va.nodes.find(e.node);
        if (nit == va.nodes.end()) return Type::Unknown;
        const auto oit = nit->second.out.find(e.pin);
        return oit == nit->second.out.end() ? Type::Unknown : oit->second;
    }

    InputInfo connectionOf(const ViAnalysis& va, const std::string& nodeId, const PinDef& pin, const Scope& scope) const
    {
        InputInfo ii;
        ii.hasDefault = pin.hasDefault;
        ii.def = pin.def;
        const auto it = scope.incoming.find(nodeId + "\n" + pin.id);
        if (it != scope.incoming.end()) {
            ii.connected = true;
            ii.source = it->second->from;
            ii.sourceType = sourceTypeOf(va, ii.source, scope);
            ii.wire = it->second->id;
        }
        return ii;
    }

    // Désigne une entrée dans un message : « l'entrée « x » de « Racine carrée » ».
    static std::string inputName(const NodeInfo& info, const PinDef& pin)
    {
        switch (info.kind) {
            case NodeKind::VarWrite: return "la variable « " + pin.name + " »";
            case NodeKind::SubVi: return "l'entrée « " + pin.name + " » du sous-VI « " + info.callee + " »";
            case NodeKind::Block: return "l'entrée « " + pin.name + " » de « " + info.block->name + " »";
            case NodeKind::Code: return "l'entrée « " + pin.name + " » du nœud de code";
            case NodeKind::ArgWrite: return "l'entrée « " + pin.name + " » de « Écrire l'argument suivant »";
            default: break;
        }
        return "l'entrée « " + pin.name + " »";
    }

    // Un objet d'une classe dérivée, ou qui implémente une interface, va là où sa base ou l'interface est attendue (0.44),
    // sans marque : c'est le même objet. Sinon, les conversions de convertible.
    bool upcast(Type from, Type to) const
    {
        return isObject(from) && isObject(to) && from != to && result_.derives(typeTagName(from.tag), typeTagName(to.tag));
    }
    bool accepts(Type from, Type to) const { return convertible(from, to) || upcast(from, to); }
    bool coercion(Type from, Type to) const { return from != to && !upcast(from, to); }
    // Le type commun de deux valeurs (unify) ; de deux objets, la classe la plus proche dont l'un et l'autre héritent (0.44).
    Type unifyTypes(Type a, Type b) const
    {
        if (!isObject(a) || !isObject(b) || a == b) return unify(a, b);
        if (upcast(a, b)) return b;
        if (upcast(b, a)) return a;
        const TypeInfo* ta = result_.findType(a);
        if (!ta) return Type::Unknown;
        for (const std::string& name : ta->ancestors)
            if (result_.derives(typeTagName(b.tag), name)) return Type::object(typeTag(name));
        return Type::Unknown;
    }

    void mismatch(const Vi& vi, const NodeInfo& info, const PinDef& pin, Type expected, Type got, const std::string& wireId)
    {
        error(vi.name, info.node->id,
              "Types incompatibles sur " + inputName(info, pin) + " : attendu " + typeLabel(expected) + ", reçu " +
                  typeLabel(got) + ".",
              pin.id, wireId);
    }

    void typeNode(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Scope& scope)
    {
        const Node& n = *info.node;
        switch (info.kind) {
            case NodeKind::Invalid:
            case NodeKind::Comment:
                return;

            case NodeKind::VarRead:
                info.out["out"] = info.var.empty() ? Type::Unknown : va.vars[info.var].type;
                return;

            case NodeKind::ArgCount:
            case NodeKind::ArgNext:
                info.out["out"] = info.outputs[0].type;
                return;

            case NodeKind::ArgWrite: {
                // Écrire l'argument suivant (0.22) : un élément de la sortie répétable. Une sortie au type
                // automatique devient un tableau de ce qu'on y écrit ainsi.
                const PinDef& pin = info.inputs[0];
                InputInfo ii = connectionOf(va, n.id, pin, scope);
                VarInfo* v = info.argVar.empty() ? nullptr : &va.vars[info.argVar];
                ii.type = v && v->type.isArray() ? v->type.element() : Type::Unknown;
                if (!ii.connected) {
                    error(vi.name, n.id, "L'entrée « valeur » de « Écrire l'argument suivant » n'est pas câblée : rien à écrire.", "in");
                } else if (v && isConcrete(ii.sourceType)) {
                    bool clash = false;
                    if (v->automatic && deadDepth_ == 0 && ii.sourceType.rank < 4) {
                        Type& seen = inferred_[info.argVar];
                        const Type written = ii.sourceType.arrayOf();
                        const Type common = seen == Type::Unknown ? written : unifyTypes(seen, written);
                        if (common == Type::Unknown) {
                            clash = true;
                            error(vi.name, n.id,
                                  "Types incompatibles sur la sortie « " + v->name + " » : elle reçoit ailleurs " + typeLabel(seen) +
                                      ", ici des éléments de type " + typeLabel(ii.sourceType) + ".",
                                  "in", ii.wire);
                        } else {
                            seen = common;
                        }
                    }
                    if (!clash && isConcrete(ii.type)) {
                        if (!accepts(ii.sourceType, ii.type)) mismatch(vi, info, pin, ii.type, ii.sourceType, ii.wire);
                        else ii.coerced = coercion(ii.sourceType, ii.type);
                    }
                }
                info.in["in"] = ii;
                return;
            }

            case NodeKind::VarWrite: {
                const PinDef& pin = info.inputs[0];
                if (info.var.empty()) {
                    info.in["in"] = connectionOf(va, n.id, pin, scope);
                    return;
                }
                VarInfo& v = va.vars[info.var];
                InputInfo ii = connectionOf(va, n.id, pin, scope);
                ii.type = v.type;
                if (v.constant) {
                    error(vi.name, n.id, "« " + v.name + " » est une constante du projet : elle se lit, elle ne s'écrit pas.", "in", ii.wire);
                    info.in["in"] = ii;
                    return;
                }
                if (!ii.connected) {
                    // Dans une méthode virtuelle pure (0.44), qui n'a pas de code, l'accès ne sert qu'à poser la sortie.
                    if (!isPureMember(vi.name))
                        report("warning", vi.name, n.id, "in", "",
                               "Rien n'est câblé sur cette écriture de « " + v.name + " » : elle ne change pas la variable.");
                } else {
                    if (!conditional_->count(n.id) && deadDepth_ == 0) v.surelyWritten = true;
                    if (isConcrete(ii.sourceType)) {
                        bool clash = false;
                        if (v.automatic && deadDepth_ == 0) {
                            // Le type se déduit de toutes les écritures : elles doivent s'accorder. Celles
                            // d'un cadre désactivé n'y participent pas : du code mis de côté ne change
                            // pas le type de ce qui s'exécute.
                            Type& seen = inferred_[info.var];
                            const Type common = seen == Type::Unknown ? ii.sourceType : unifyTypes(seen, ii.sourceType);
                            if (common == Type::Unknown) {
                                clash = true;
                                error(vi.name, n.id,
                                      "Types incompatibles sur la variable « " + v.name + " » : elle reçoit ailleurs " + typeLabel(seen) +
                                          ", ici " + typeLabel(ii.sourceType) + ".",
                                      "in", ii.wire);
                            } else {
                                seen = common;
                            }
                        }
                        if (!clash && isConcrete(ii.type)) {
                            if (!accepts(ii.sourceType, ii.type)) mismatch(vi, info, pin, ii.type, ii.sourceType, ii.wire);
                            else ii.coerced = coercion(ii.sourceType, ii.type);
                        }
                    }
                }
                info.in["in"] = ii;
                return;
            }

            case NodeKind::SubVi: {
                // Un VI générique (0.55) : T se déduit de ce qui est câblé, puis l'instance de ce type donne ses sorties.
                if (project_.vis.count(info.callee) && result_.vis[info.callee].iface.generic) {
                    typeGenericCall(vi, va, info, scope);
                    return;
                }
                for (const PinDef& pin : info.inputs) {
                    InputInfo ii = connectionOf(va, n.id, pin, scope);
                    ii.type = pin.type;
                    if (ii.connected && isConcrete(ii.sourceType) && isConcrete(ii.type)) {
                        if (!accepts(ii.sourceType, ii.type)) mismatch(vi, info, pin, ii.type, ii.sourceType, ii.wire);
                        else ii.coerced = coercion(ii.sourceType, ii.type);
                    }
                    info.in[pin.id] = ii;
                }
                for (const PinDef& pin : info.outputs) info.out[pin.id] = pin.type;
                if (project_.vis.count(info.callee) && info.callee != vi.name && result_.hasErrors(info.callee))
                    error(vi.name, n.id, "Le sous-VI « " + info.callee + " » contient des erreurs.");
                return;
            }

            case NodeKind::Code: {
                for (const PinDef& pin : info.inputs) {
                    InputInfo ii = connectionOf(va, n.id, pin, scope);
                    ii.type = pin.type;
                    if (!ii.connected) {
                        error(vi.name, n.id, "L'entrée « " + pin.name + " » de ce nœud de code n'est pas câblée.", pin.id);
                    } else if (isConcrete(ii.sourceType) && isConcrete(ii.type)) {
                        if (!accepts(ii.sourceType, ii.type)) mismatch(vi, info, pin, ii.type, ii.sourceType, ii.wire);
                        else ii.coerced = coercion(ii.sourceType, ii.type);
                    }
                    info.in[pin.id] = ii;
                }
                for (const PinDef& pin : info.outputs) info.out[pin.id] = pin.type;
                typeCodeCalls(vi, va, info);   // les VI que son texte appelle (0.55)
                return;
            }

            case NodeKind::CallSite:
            case NodeKind::ArgText:
                for (const PinDef& pin : info.outputs) info.out[pin.id] = pin.type;
                return;

            case NodeKind::Block:
                typeBlock(vi, va, info, scope);
                return;

            case NodeKind::While:
            case NodeKind::For:
            case NodeKind::Case:
            case NodeKind::Sequence:
            case NodeKind::Disable:
            case NodeKind::Timed:
            case NodeKind::Try:
            case NodeKind::Task:
            case NodeKind::Exclusive:
            case NodeKind::Specialize:
            case NodeKind::Event:
                typeStructure(vi, va, info, scope);
                return;
        }
    }

    // --- Les VI génériques (0.55) ---

    // Le lieu d'un appel, pour les messages : « « Main », bloc n7 », « « Main », nœud de code n5 ».
    static std::string callPlace(const Vi& vi, const Node& n, bool code = false)
    {
        return "« " + vi.name + " », " + (code ? "nœud de code " : "bloc ") + n.id;
    }

    // Un VI générique (0.55) devient un modèle de fonction, que le projet appelle d'un diagramme ou d'un nœud de code. Il n'est
    // pas le VI principal, qu'aucun appel ne lui donne T ; ni un membre de classe, ni une surcharge, ni de forme variadique. Il
    // a une entrée générique au moins, d'où chaque appel déduit T.
    void checkGeneric(const Vi& vi, const ViAnalysis& va)
    {
        const std::string what = "Le VI « " + vi.name + " » est générique (une entrée ou une sortie de type quelconque ou nombre)";
        if (vi.name == project_.mainVi)
            error(vi.name, "", what + " : il ne peut pas être le VI principal, qu'aucun appel ne lui donne le type de ses entrées. Choisissez leur type.");
        if (vi.isMember())
            error(vi.name, "", "Le membre « " + vi.member + " » de la classe « " + vi.cls +
                                   " » a une entrée ou une sortie de type générique : un membre de classe ne peut pas l'être. Choisissez leur type.");
        else if (va.iface.overloads.size() > 1)
            error(vi.name, "", what + " : il ne peut pas être une surcharge de « " + va.iface.fn + " ». Donnez-lui son propre nom de fonction.");
        if (!va.iface.form.empty())
            error(vi.name, "", what + " : sa forme variadique (liste du C ou modèle variadique) ne va pas avec un modèle de fonction. "
                                      "Choisissez la forme tableau.");
        bool input = false;
        for (const Terminal& t : va.iface.inputs) input = input || isGenericBase(t.type.base);
        if (!input)
            error(vi.name, "", what + " : il lui faut une entrée générique, d'où chaque appel déduit le type T ; une sortie générique seule ne "
                                      "le dit pas.");
    }

    // Ce qui empêche T d'être le type t pour un VI générique d'interface ci (0.55) ; vide si rien. T est une valeur (ni une
    // référence, ni une session, ni un objet), un nombre réel si une borne est « num », et un tableau de T, s'il en faut un, a
    // ses dimensions.
    static std::string genericFault(const ViInterface& ci, Type t)
    {
        if (!isConcrete(t) || !isValueBase(t.base) || hasItem(t))
            return "T est une valeur, nombre, booléen, chaîne, tableau, cluster…, et non " + typeLabel(t);
        bool numeric = false;
        int extra = 0;
        for (const std::vector<Terminal>* side : {&ci.inputs, &ci.outputs})
            for (const Terminal& x : *side)
                if (isGenericBase(x.type.base)) {
                    numeric = numeric || x.type.base == Base::Num;
                    extra = std::max(extra, x.type.rank);
                }
        if (numeric && !isNumeric(t)) return "T est un nombre réel (une entrée ou une sortie « nombre »), et non " + typeLabel(t);
        if (extra > 0 && isUnarrayable(t.base)) return "le VI en fait un tableau, et " + typeLabel(t) + " ne forme pas de tableau";
        if (t.rank + extra > kMaxRank) return "le VI en fait un tableau de plus de " + std::to_string(kMaxRank) + " dimensions";
        return std::string();
    }

    // La valeur initiale d'une borne générique convient-elle à T ? Aucune valeur : celle du type.
    static bool defaultFits(Type t, const Json& def)
    {
        return def.isNull() || isValueOf(t, def) || (t == Type::Bool && def.isBool());
    }

    // Ce que l'appel d'une instance fautive dit (0.55) : sa première erreur, et où elle est dans le VI.
    static std::string instanceFault(const std::string& callee, const ViInstance& inst)
    {
        const std::string head = "Le VI générique « " + callee + " » ne s'applique pas ici, avec T = " + typeLabel(inst.param);
        for (const Diagnostic& d : inst.diagnostics) {
            if (d.severity != "error") continue;
            std::string message = d.message;
            if (!message.empty() && message.back() == '.') message.pop_back();
            if (!message.empty() && message[0] >= 'A' && message[0] <= 'Z') message[0] = static_cast<char>(message[0] - 'A' + 'a');
            return head + " : " + message + (d.node.empty() ? std::string() : " (bloc " + d.node + " du VI)") + ".";
        }
        return head + ".";
    }

    // Une demande de l'instance « key » du VI générique « callee » (0.55) : d'où elle vient décide si le programme l'exécute.
    // D'un code hors de toute instance, et qui n'est pas dans le cadre écarté d'une désactivation : oui. D'une instance : si
    // le programme exécute celle-ci. De l'analyse d'un VI générique lui-même, T inconnu : non.
    void noteInstanceUse(const Vi& vi, const ViAnalysis& va, const std::string& callee, const std::string& key)
    {
        if (deadDepth_ > 0) return;
        const std::string target = callee + '\n' + key;
        if (va.param.base != Base::Unknown) instanceEdges_[vi.name + '\n' + typeId(va.param)].insert(target);
        else if (!va.iface.generic) instanceRoots_.insert(target);
    }

    // L'instance du VI générique « name » pour le type param (0.55), analysée à sa première demande : son diagramme vérifié
    // avec ce type, comme s'il était le VI. Nulle si le VI n'en a pas (un VI générique qui s'appelle lui-même : describe le dit).
    const ViInstance* instanceOf(const std::string& name, Type param, const std::string& caller)
    {
        const std::string key = typeId(param);
        for (ViInstance& i : result_.instances[name])
            if (i.key == key) {
                if (std::find(i.callers.begin(), i.callers.end(), caller) == i.callers.end()) i.callers.push_back(caller);
                return &i;
            }
        const auto base = genericBase_.find(name);
        if (base == genericBase_.end() || instancing_.count(name)) return nullptr;
        ViInstance made;
        made.param = param;
        made.key = key;
        made.callers.push_back(caller);
        made.analysis = base->second;
        ViAnalysis& ia = made.analysis;
        ia.param = param;
        const auto concrete = [&](Type t) { return isGenericBase(t.base) && !hasItem(t) ? param.withRank(param.rank + t.rank) : t; };
        for (auto& kv : ia.vars) kv.second.type = concrete(kv.second.type);
        for (Terminal& t : ia.iface.inputs) t.type = concrete(t.type);
        for (Terminal& t : ia.iface.outputs) t.type = concrete(t.type);
        // Son analyse prend la place de celle du VI le temps de se faire : ce qui la lit sous le nom du VI la trouve. Celle de
        // l'appelant attend, et reprend ensuite où elle en était.
        std::set<std::string> nodeIds = std::move(viNodeIds_);
        const std::set<std::string>* conditional = conditional_;
        std::map<std::string, Type> inferred = std::move(inferred_);
        const int dead = deadDepth_;
        const int quiet = quietDepth_;   // demandée depuis un cadre qui ne se vérifie pas (0.57) : elle, si
        const std::size_t mark = result_.diagnostics.size();
        deadDepth_ = 0;
        quietDepth_ = 0;
        instancing_.insert(name);
        const Vi& vi = project_.vis.at(name);
        std::swap(result_.vis[name], ia);
        // Une sortie générique part de sa valeur initiale : elle doit convenir à T.
        for (const Terminal& t : result_.vis[name].iface.outputs) {
            const Variable* v = vi.findVariable(t.id);
            if (v && isGenericBase(parseType(v->type).base) && !defaultFits(t.type, t.def))
                error(name, "", "La valeur initiale de la sortie « " + t.name + " » (" + t.def.dumpInline() + ") ne convient pas à T, ici " +
                                    typeLabel(param) + " : retirez-la.");
        }
        analyzeVi(vi);
        std::swap(result_.vis[name], ia);
        instancing_.erase(name);
        made.diagnostics.assign(result_.diagnostics.begin() + static_cast<std::ptrdiff_t>(mark), result_.diagnostics.end());
        result_.diagnostics.resize(mark);
        viNodeIds_ = std::move(nodeIds);
        conditional_ = conditional;
        inferred_ = std::move(inferred);
        deadDepth_ = dead;
        quietDepth_ = quiet;
        std::vector<ViInstance>& list = result_.instances[name];
        list.push_back(std::move(made));
        return &list.back();
    }

    // L'appel d'un VI générique (0.55). T se déduit de ce que reçoivent ses entrées génériques, par la règle des blocs de base :
    // chacune lie T à ce qu'elle reçoit, moins ses dimensions déclarées (« any[] » à l'élément du tableau), et toutes s'accordent
    // sur un type commun, où une valeur plus étroite est convertie ; un VI numérique travaille en flottant quand rien ne le dit.
    // L'instance de ce type donne ses sorties, et ses fautes sont dites ici aussi. Dans un VI générique lui-même, ce qui dépend
    // de son propre T reste inconnu : l'appel attend les instances.
    void typeGenericCall(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Scope& scope)
    {
        const Node& n = *info.node;
        const ViInterface& ci = result_.vis[info.callee].iface;
        Type generic = Type::Unknown;
        bool numeric = false;
        bool conflict = false;
        bool open = false;   // une entrée générique reçoit ce que l'analyse ne connaît pas encore
        for (const PinDef& pin : info.inputs) {
            InputInfo ii = connectionOf(va, n.id, pin, scope);
            ii.type = pin.type;
            if (isGeneric(pin.type)) {
                numeric = numeric || pin.type.base == Base::Num;
                if (ii.connected && !isConcrete(ii.sourceType)) {
                    open = true;
                } else if (ii.connected) {
                    const Type source = ii.sourceType;
                    Type bound = source.rank >= pin.type.rank && !hasItem(source) ? source.withRank(source.rank - pin.type.rank) : Type::Unknown;
                    if (pin.type.base == Base::Num && bound.base == Base::Enum) bound = Type(Base::I32, bound.rank);   // son entier
                    const bool fits = isConcrete(bound) && isValueBase(bound.base) && (pin.type.base != Base::Num || isNumeric(bound));
                    if (!fits) {
                        mismatch(vi, info, pin, pin.type, source, ii.wire);
                        conflict = true;
                    } else if (generic == Type::Unknown) {
                        generic = bound;
                    } else if (const Type u = unifyTypes(generic, bound); u == Type::Unknown) {
                        error(vi.name, n.id,
                              "Types incompatibles : les entrées génériques de « " + info.callee + " » partagent le type T (" + typeLabel(generic) +
                                  " et " + typeLabel(bound) + " reçus).",
                              pin.id, ii.wire);
                        conflict = true;
                    } else {
                        generic = u;
                    }
                }
            }
            info.in[pin.id] = ii;
        }
        if (conflict || open) generic = Type::Unknown;
        else if (generic == Type::Unknown && numeric) generic = Type::F64;   // comme un bloc numérique : en flottant
        if (generic != Type::Unknown) {
            if (const std::string fault = genericFault(ci, generic); !fault.empty()) {
                error(vi.name, n.id, "Le VI générique « " + info.callee + " » ne prend pas ce type : " + fault + ".");
                generic = Type::Unknown;
            }
        } else if (!conflict && !open) {
            std::string names;
            for (const Terminal& t : ci.inputs)
                if (isGenericBase(t.type.base)) names += (names.empty() ? "« " : ", « ") + t.name + " »";
            if (!names.empty())   // sans entrée générique, le VI a son erreur : l'appel la signale plus bas
                error(vi.name, n.id,
                      "Le VI générique « " + info.callee + " » ne sait pas quel type T prendre : câblez l'une de ses entrées génériques (" + names + ").");
        }
        const ViInstance* inst = nullptr;
        if (generic != Type::Unknown) {
            info.generic = generic;
            info.instance = typeId(generic);
            noteInstanceUse(vi, va, info.callee, info.instance);
            inst = instanceOf(info.callee, generic, callPlace(vi, n));
        }
        // Les entrées, T connu : leur type, leurs conversions ; non câblée, une entrée générique part de sa valeur initiale.
        for (const PinDef& pin : info.inputs) {
            InputInfo& ii = info.in[pin.id];
            if (isGeneric(pin.type)) ii.type = generic == Type::Unknown ? Type::Unknown : generic.withRank(generic.rank + pin.type.rank);
            if (!ii.connected && isGeneric(pin.type) && isConcrete(ii.type) && !defaultFits(ii.type, pin.def))
                error(vi.name, n.id,
                      "L'entrée « " + pin.name + " » de « " + info.callee + " » n'est pas câblée, et sa valeur initiale (" + pin.def.dumpInline() +
                          ") ne convient pas à T, ici " + typeLabel(ii.type) + " : câblez-la.",
                      pin.id);
            if (ii.connected && isConcrete(ii.sourceType) && isConcrete(ii.type)) {
                if (!accepts(ii.sourceType, ii.type)) mismatch(vi, info, pin, ii.type, ii.sourceType, ii.wire);
                else ii.coerced = coercion(ii.sourceType, ii.type);
            }
        }
        // Les sorties : celles de l'instance ; T inconnu dans un VI générique, celles qui suivent T restent génériques.
        for (const PinDef& pin : info.outputs) {
            const std::string id = pin.repeats ? pin.origin : pin.id;
            Type t = Type::Unknown;
            if (inst) {
                for (const Terminal& x : inst->analysis.iface.outputs)
                    if (x.id == id) t = pin.repeats ? x.type.element() : x.type;
            } else if (open && isGeneric(pin.type)) {
                t = pin.type;
            }
            info.out[pin.id] = t;
        }
        if (inst && !inst->ok()) error(vi.name, n.id, instanceFault(info.callee, *inst));
        // Ce qui ne va pas dans le VI quel que soit T : son interface (checkGeneric, buildInterface).
        else if (info.callee != vi.name && result_.hasErrors(info.callee)) error(vi.name, n.id, "Le sous-VI « " + info.callee + " » contient des erreurs.");
    }

    // Le type que nomme un texte de C++ entre chevrons (0.55), écrit comme le code généré l'écrit : « double », « int32_t »,
    // « std::string », « std::vector<double> », « flt::Mesure ». Les noms courants du C++ aussi : « int », « long long »,
    // « unsigned », « std::int32_t », « std::complex<double> ». Unknown si ce n'est pas un type que Filaire connaît.
    Type typeFromCpp(const std::string& text) const
    {
        std::string s;
        for (const char c : text) {
            if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
                if (!s.empty() && s.back() != ' ') s += ' ';
            } else {
                s += c;
            }
        }
        s = trim(s);
        // Une espace n'est permise qu'entre deux mots : « unsigned long long », pas « std::vector< double > ».
        std::string tight;
        for (std::size_t i = 0; i < s.size(); ++i) {
            const auto word = [](char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_'; };
            if (s[i] == ' ' && !(i > 0 && word(s[i - 1]) && i + 1 < s.size() && word(s[i + 1]))) continue;
            tight += s[i];
        }
        s = tight;
        int rank = 0;
        const std::string vec = "std::vector<";
        while (startsWith(s, vec) && endsWith(s, ">") && rank <= kMaxRank) {
            s = s.substr(vec.size(), s.size() - vec.size() - 1);
            ++rank;
        }
        static const std::pair<const char*, const char*> names[] = {
            {"bool", "bool"},        {"int32_t", "i32"},           {"int", "i32"},     {"double", "f64"},
            {"float", "f32"},        {"int8_t", "i8"},             {"uint8_t", "u8"},  {"int16_t", "i16"},
            {"uint16_t", "u16"},     {"uint32_t", "u32"},          {"unsigned", "u32"}, {"unsigned int", "u32"},
            {"int64_t", "i64"},      {"long long", "i64"},         {"uint64_t", "u64"}, {"unsigned long long", "u64"},
            {"std::string", "string"}, {"flrt::Complex", "c64"},   {"std::complex<double>", "c64"},
            {"flrt::Matrix", "mat"}, {"flrt::Image", "image"},     {"flrt::Sound", "sound"},
        };
        if (startsWith(s, "std::") && endsWith(s, "_t")) s = s.substr(5);   // std::int32_t
        std::string name;
        for (const auto& p : names)
            if (s == p.first) name = p.second;
        if (name.empty()) {
            const std::string ident = startsWith(s, "flt::") ? s.substr(5) : s;
            for (const TypeInfo& t : result_.types)
                if (t.ident == ident && !t.isClass) name = t.name;
        }
        if (name.empty() || rank > kMaxRank) return Type::Unknown;
        for (int k = 0; k < rank; ++k) name += "[]";
        return typeOf(name);
    }

    // Les VI que le texte d'un nœud de code appelle par leur nom (0.55), comme des sous-VI : le code généré inclut leur en-tête.
    // Un VI générique avec son type entre chevrons (vi_Carre<float>) : l'instance de ce type, vérifiée comme un appel dessiné ;
    // sans chevrons, le C++ déduit T des arguments, parmi les instances que le projet emploie.
    void typeCodeCalls(const Vi& vi, ViAnalysis& va, NodeInfo& info)
    {
        const Node& n = *info.node;
        std::set<std::string> seen;
        for (const NamedCall& call : namedCalls(n.props[kCodeText].asString(), codeNames_)) {
            const std::vector<std::string>& keys = codeNames_.at(call.ident);
            for (const std::string& key : keys)
                if (seen.insert(key).second) info.named.push_back(key);
            const std::string& callee = keys.front();
            bool recursive = false;
            for (const std::string& key : keys) recursive = recursive || key == vi.name || recursiveCalls_.count({vi.name, key}) > 0;
            if (recursive) {
                error(vi.name, n.id, "Appel récursif : un VI ne peut pas s'appeler lui-même, directement ou non (« " + callee + " », par « " +
                                         call.ident + " »).");
                continue;
            }
            if (!call.explicitArgs) continue;
            const std::string written = call.ident + "<" + call.args + ">";
            const ViInterface& ci = result_.vis[callee].iface;
            if (!ci.generic) {
                error(vi.name, n.id, "« " + written + " » : « " + callee + " » n'est pas un VI générique. Appelez-le sans type entre chevrons.");
                continue;
            }
            const Type t = typeFromCpp(call.args);
            if (!isConcrete(t)) {
                error(vi.name, n.id, "« " + written + " » : Filaire ne lit pas ce type. Écrivez-le comme le code généré : double, int32_t, "
                                     "std::string, std::vector<double>, flt::Mesure…");
                continue;
            }
            if (const std::string fault = genericFault(ci, t); !fault.empty()) {
                error(vi.name, n.id, "« " + written + " » : le VI générique « " + callee + " » ne prend pas ce type : " + fault + ".");
                continue;
            }
            noteInstanceUse(vi, va, callee, typeId(t));
            const ViInstance* inst = instanceOf(callee, t, callPlace(vi, n, true));
            if (inst && !inst->ok()) error(vi.name, n.id, instanceFault(callee, *inst));
        }
    }

    // Les deux nœuds de l'appel (0.55) : « Lieu de l'appel », où le VI est appelé ; « Texte de l'argument », ce qui est câblé, à
    // l'appel, sur l'une de ses entrées. Le générateur leur passe ces valeurs en arguments cachés : un membre de classe n'en a
    // pas, ni un VI de forme variadique, où rien ne peut suivre la liste ou le paquet.
    void describeCallNode(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const ViAnalysis& va = result_.vis[vi.name];
        const bool site = n.type == kNodeCallSite;
        const std::string title = site ? "« Lieu de l'appel »" : "« Texte de l'argument »";
        if (site) {
            info.kind = NodeKind::CallSite;
            info.outputs.push_back(makePin("lieu", "lieu", Type::String));
            info.outputs.push_back(makePin("vi", "VI", Type::String));
            info.outputs.push_back(makePin("bloc", "bloc", Type::String));
            info.outputs.push_back(makePin("fichier", "fichier", Type::String));
            info.outputs.push_back(makePin("ligne", "ligne", Type::I32));
        } else {
            info.kind = NodeKind::ArgText;
            info.outputs.push_back(makePin("out", "texte", Type::String));
        }
        if (vi.isMember()) {
            error(vi.name, n.id, title + " ne se pose que dans un VI : un membre de classe s'exécute par le nœud « Méthode », qui ne lui dit pas "
                                         "d'où il vient.");
            return;
        }
        if (!va.iface.form.empty()) {
            error(vi.name, n.id, title + " ne va pas avec la forme variadique du VI (liste du C ou modèle variadique) : ses arguments cachés n'y "
                                         "trouvent pas de place. Choisissez la forme tableau.");
            return;
        }
        if (site) return;
        const std::string id = n.props["var"].asString();
        const Terminal* t = nullptr;
        for (const Terminal& in : va.iface.inputs)
            if (in.id == id) t = &in;
        if (!t) {
            error(vi.name, n.id, id.empty() ? "« Texte de l'argument » ne désigne aucune entrée du VI : choisissez-la dans ses propriétés."
                                            : "« Texte de l'argument » désigne une entrée que le VI n'a pas, ou plus : choisissez-en une autre.");
            return;
        }
        if (t->repeats) {
            error(vi.name, n.id, "« Texte de l'argument » ne lit pas l'entrée répétable « " + t->name + " » : l'appel lui donne plusieurs valeurs.");
            return;
        }
        info.argVar = id;
    }

    // Les instances des VI génériques, une fois tous les VI analysés (0.55). Celles qu'exécute le programme : celles qu'appelle du
    // code hors de toute instance, et celles qu'elles appellent. Les diagnostics de chaque VI générique : ceux de son analyse,
    // T inconnu, qu'une instance confirme (tous s'il n'en a pas), puis ceux de ses instances, avec le type et l'appel qui les
    // font. Enfin la forme, dans sa fonction, de ses sorties automatiques.
    void finishInstances()
    {
        std::set<std::string> live;
        std::vector<std::string> todo(instanceRoots_.begin(), instanceRoots_.end());
        while (!todo.empty()) {
            const std::string at = todo.back();
            todo.pop_back();
            if (!live.insert(at).second) continue;
            const auto next = instanceEdges_.find(at);
            if (next != instanceEdges_.end()) todo.insert(todo.end(), next->second.begin(), next->second.end());
        }
        const auto same = [](const Diagnostic& a, const Diagnostic& b) {
            return a.severity == b.severity && a.vi == b.vi && a.node == b.node && a.pin == b.pin && a.message == b.message && a.line == b.line;
        };
        for (const auto& kv : project_.vis) {
            ViAnalysis& va = result_.vis[kv.first];
            if (!va.iface.generic) continue;
            std::vector<const ViInstance*> used;
            for (ViInstance& inst : result_.instances[kv.first]) {
                inst.live = live.count(kv.first + '\n' + inst.key) > 0;
                if (inst.live) used.push_back(&inst);
            }
            std::vector<Diagnostic> kept;
            for (const Diagnostic& d : ownDiagnostics_[kv.first]) {
                bool confirmed = used.empty();
                for (const ViInstance* inst : used)
                    confirmed = confirmed || std::any_of(inst->diagnostics.begin(), inst->diagnostics.end(), [&](const Diagnostic& e) { return same(d, e); });
                if (confirmed) kept.push_back(d);
            }
            result_.diagnostics.insert(result_.diagnostics.end(), kept.begin(), kept.end());
            for (const ViInstance* inst : used) {
                std::string where = " (avec T = " + typeLabel(inst->param);
                if (!inst->callers.empty()) {
                    where += ", à l'appel de " + inst->callers.front();
                    const std::size_t more = inst->callers.size() - 1;
                    if (more > 0) where += " et de " + std::to_string(more) + (more > 1 ? " autres" : " autre");
                }
                where += ")";
                for (const Diagnostic& d : inst->diagnostics) {
                    if (std::any_of(kept.begin(), kept.end(), [&](const Diagnostic& k) { return same(k, d); })) continue;
                    Diagnostic e = d;
                    const bool stop = !e.message.empty() && e.message.back() == '.';
                    if (stop) e.message.pop_back();
                    e.message += where + ".";
                    result_.diagnostics.push_back(e);
                }
            }
            // Une sortie automatique : T, ou un tableau de T, si elle le suit dans chaque instance ; sinon le type, le même partout,
            // que le diagramme y écrit. Ni l'un ni l'autre : le C++ ne saurait pas l'écrire.
            if (used.empty()) continue;
            const Vi& vi = kv.second;
            for (Terminal& t : va.iface.outputs) {
                const Variable* v = vi.findVariable(t.id);
                if (!v || isGenericBase(parseType(v->type).base) || isConcrete(typeOf(v->type))) continue;
                bool follows = true, uniform = true, known = true;
                int shift = -1;
                Type first = Type::Unknown;
                std::vector<std::string> seen;
                for (const ViInstance* inst : used) {
                    Type ty = Type::Unknown;
                    for (const Terminal& x : inst->analysis.iface.outputs)
                        if (x.id == t.id) ty = x.type;
                    if (!isConcrete(ty)) {
                        known = false;
                        break;
                    }
                    seen.push_back(typeLabel(ty) + " avec T = " + typeLabel(inst->param));
                    if (first == Type::Unknown) first = ty;
                    else if (ty != first) uniform = false;
                    const int r = ty.rank - inst->param.rank;
                    if (r < 0 || hasItem(ty) || ty.withRank(inst->param.rank) != inst->param) follows = false;
                    else if (shift < 0) shift = r;
                    else if (shift != r) follows = false;
                }
                if (!known) continue;   // une instance fautive : son erreur est déjà dite
                if (follows && shift >= 0) {
                    t.type = Type(Base::Any, shift);
                } else if (uniform) {
                    t.type = first;
                } else {
                    t.type = Type::Unknown;
                    error(kv.first, va.vars[t.id].firstNode,
                          "La sortie « " + t.name + " » change de type avec T sans le suivre (" + join(seen, ", ") +
                              ") : le modèle de fonction ne saurait pas l'écrire. Déclarez son type, ou employez le VI avec des types où elle "
                              "suit T.");
                }
            }
        }
    }

    // Les variables qu'une tâche partage (0.29), connues après l'analyse de tous les VI : les instances d'un VI générique (0.55)
    // les partagent comme lui.
    void shareInInstances()
    {
        for (auto& kv : result_.instances) {
            const ViAnalysis& own = result_.vis[kv.first];
            for (ViInstance& inst : kv.second)
                for (auto& vk : inst.analysis.vars) {
                    const auto it = own.vars.find(vk.first);
                    if (it != own.vars.end()) vk.second.shared = it->second.shared;
                }
        }
    }

    static std::string notArrayOutput(const std::string& name)
    {
        return "La sortie répétable « " + name + " » doit être un tableau : chacun de ses éléments sort par sa propre sortie de l'appel.";
    }

    // Nombre d'exemplaires d'un appel (propriété « repeat » du nœud) : de 1 à kViRepeatMax,
    // kViRepeatDefault si le nœud n'en dit rien. t est l'entrée répétable du VI appelé, ou sa sortie
    // répétable s'il n'a qu'elle (output). Un nombre hors de ces bornes est signalé, dans les mots de
    // l'éditeur (blocks.js, inputRange) : le nombre d'entrées, ou de sorties.
    int viRepeatCount(const Vi& vi, const Node& n, const Terminal& t, const std::string& callee, bool output)
    {
        if (!n.props.has(kPropRepeat)) return kViRepeatDefault;
        const Json& asked = n.props[kPropRepeat];
        const bool whole = asked.isNumber() && asked.asNumber() == static_cast<double>(asked.asInt(0));
        if (!whole || asked.asInt(0) < 1 || asked.asInt(0) > kViRepeatMax) {
            error(vi.name, n.id, std::string(output ? "Le nombre de sorties « " : "Le nombre d'entrées « ") + t.name + " » du sous-VI « " +
                                     callee + " » va de 1 à " + std::to_string(kViRepeatMax) + ".");
            return !whole || asked.asInt(0) < 1 ? 1 : kViRepeatMax;
        }
        return asked.asInt(0);
    }

    // Un tableau câblé sur une entrée d'un bloc « map » se reçoit élément par élément si son élément
    // convient à la broche : un nombre pour une broche numérique, un booléen ou une chaîne pour la
    // leur, toute valeur simple pour « any ». Sinon c'est une erreur de type, qui nomme le tableau.
    // Un complexe convient à une broche flottante ou numérique d'un bloc « complex », à une broche
    // complexe, et à « any » (0.17).
    static bool elementFits(Type pin, Base element, bool complexOk)
    {
        // Un nombre réel (0.39 : de tout type), ou une énumération, qui vaut son entier.
        const bool number = isRealBase(element) || element == Base::Enum;
        const bool complex = element == Base::Complex;
        if (isIntegerBase(pin.base) || pin.base == Base::F32) return number;
        switch (pin.base) {
            case Base::F64:
            case Base::Num: return number || (complexOk && complex);
            case Base::Bool: return element == Base::Bool;
            case Base::String: return element == Base::String;
            case Base::Complex: return isRealBase(element) || complex;
            case Base::Any: return number || complex || element == Base::Bool || element == Base::String || element == Base::Cluster;   // un cluster (0.38)
            default: return false;
        }
    }

    // Les opérateurs des classes (0.46). Une méthode qui en définit un (Vi::op) est publique ; elle a une seule entrée, ce
    // qui est à droite de l'opérateur (y dans x + y), et une seule sortie, son résultat, d'un type déclaré ; celui de « == »
    // et de « < » est un booléen. Les blocs qui l'appliquent lisent ces types avant d'analyser son diagramme. Un opérateur qui
    // enfreint l'une de ces règles n'est proposé à aucun bloc (badOperators_).
    // Les membres de classe (0.47), une fois connues les interfaces : une méthode de classe n'est ni virtuelle, ni constante,
    // ni d'une interface ; une classe à instance unique n'est pas abstraite, et son objet se crée par un seul constructeur,
    // sans entrée, le sien ou celui dont elle hérite ; une classe finale n'est pas abstraite.
    void checkClassMembers()
    {
        for (const auto& kv : project_.vis) {
            const Vi& vi = kv.second;
            if (!vi.isMember() || vi.role != kRoleMethod || !vi.isStatic) continue;
            const TypeInfo* t = result_.findType(vi.cls);
            const std::string what = "« " + vi.member + " » est une méthode de classe";
            if (t && t->isInterface)
                error(kv.first, "", what + " : une interface ne promet que des méthodes d'objet, que les classes qui l'implémentent redéfinissent. "
                                           "Faites-en une méthode de l'objet.");
            else if (vi.isPure || vi.isVirtual)
                error(kv.first, "", what + " : elle s'exécute sans objet, elle ne peut pas être virtuelle. Choisissez « — » dans sa colonne « Virtuelle ».");
            if (vi.isConst)
                error(kv.first, "", what + " : sans objet, elle n'a rien à garder constant. Choisissez l'une ou l'autre sorte.");
        }
        for (const TypeInfo& t : result_.types) {
            if (!t.isClass || t.isInterface) continue;
            if (t.isFinal && t.isAbstract)
                error("", "", "La classe « " + t.name + " » est finale et abstraite : aucune classe n'en dérivera pour redéfinir ses méthodes "
                                  "virtuelles pures. Redéfinissez-les dans « " + t.name + " », ou décochez « Finale ».");
            if (!t.isSingleton) continue;
            if (t.isAbstract) {
                error("", "", "La classe « " + t.name + " » est à instance unique et abstraite : son objet ne pourrait pas se créer. Redéfinissez ses "
                                  "méthodes virtuelles pures, ou décochez « Instance unique ».");
                continue;
            }
            const std::vector<std::string>* ctors = constructorsFor(t);
            if (!ctors) continue;
            const bool own = ctors == &t.constructors;
            if (own && ctors->size() > 1) {
                for (const std::string& key : *ctors)
                    error(key, "", "La classe « " + t.name + " » est à instance unique : son objet se crée de lui-même, par un seul constructeur ; elle en a " +
                                       std::to_string(ctors->size()) + ". Gardez-en un.");
                continue;
            }
            const std::string& ctor = ctors->front();
            if (!result_.vis[ctor].iface.inputs.empty()) {
                const std::string message = "La classe « " + t.name + " » est à instance unique : son objet se crée de lui-même, à son premier usage, "
                                            "sans rien recevoir ; le constructeur" + (own ? "" : " de « " + project_.vis.at(ctor).cls + " », dont elle hérite,") +
                                            " a des entrées. " + (own ? "Retirez-les." : "Donnez-lui son propre constructeur, sans entrée.");
                error(own ? ctor : std::string(), "", message);
            }
        }
    }

    // Un nœud dont l'entrée pin reçoit « Cet objet » (0.47), directement ou par « Méthode », « Propriétés », « Assembler » ou
    // « Désassembler » sur un objet, qui le rendent : la règle du générateur (fromSelf), qui écrit alors l'appel sur this.
    bool fromSelf(const ViAnalysis& va, const NodeInfo& info, const std::string& pin) const
    {
        const NodeInfo* at = &info;
        for (int depth = 0; depth < 256; ++depth) {
            const auto it = at->in.find(depth == 0 ? pin : std::string("o"));
            if (it == at->in.end() || !it->second.connected) return false;
            const auto source = va.nodes.find(it->second.source.node);
            if (source == va.nodes.end() || !source->second.node) return false;
            const std::string& type = source->second.node->type;
            if (type == kNodeSelf) return true;
            const BlockDef* b = source->second.block;
            const bool passes = it->second.source.pin == "out" &&
                                (type == kNodeInvoke || type == kNodeObjProp ||
                                 ((type == kNodeBundle || type == kNodeUnbundle) && b && b->input("o") && isObject(b->input("o")->type)));
            if (!passes) return false;
            at = &source->second;
        }
        return false;
    }

    // Une méthode constante (0.47) ne change pas l'objet sur lequel elle s'exécute : sur « Cet objet », « Propriétés »
    // n'écrit rien, et ne lit que par des getters constants ; « Méthode » n'appelle que des méthodes constantes, un bloc
    // n'applique que des opérateurs constants ; « Assembler » n'y écrit rien. Le C++ le refuserait (const).
    void checkConstMembers()
    {
        for (const auto& kv : project_.vis) {
            const Vi& vi = kv.second;
            if (!vi.isMember() || vi.role != kRoleMethod || !vi.isConst || vi.isStatic) continue;
            const ViAnalysis& va = result_.vis[kv.first];
            const std::string what = "« " + vi.member + " » est une méthode constante : ";
            for (const auto& nk : va.nodes) {
                const NodeInfo& info = nk.second;
                if (!info.node || !info.block) continue;
                const Node& n = *info.node;
                if (n.type == kNodeObjProp && !n.props[kPropStatic].asBool(false) && fromSelf(va, info, "o")) {
                    const TypeInfo* t = result_.findType(n.props["type"].asString());
                    if (!t) continue;
                    for (const Json& item : n.props["items"].items()) {
                        const std::string s = item.asString();
                        const bool write = !s.empty() && s[0] == '=';
                        const FieldInfo* f = result_.classField(*t, write ? s.substr(1) : s);
                        if (!f || f->isStatic) continue;
                        if (write) {
                            error(kv.first, n.id, what + "elle ne change pas les attributs de cet objet (« " + f->name + " »). Écrivez-le dans une "
                                                         "méthode qui ne l'est pas, ou choisissez une autre sorte pour celle-ci.");
                        } else if (vi.cls != f->owner && !f->getter.empty()) {
                            const auto getter = project_.vis.find(memberKey(f->owner, f->getter));
                            if (getter != project_.vis.end() && !getter->second.isConst)
                                error(kv.first, n.id, what + "elle lit « " + f->name + " » par le getter « " + f->getter + " » de « " + f->owner +
                                                             " », qui ne l'est pas. Rendez ce getter constant.");
                        }
                    }
                } else if (n.type == kNodeInvoke && !info.callee.empty() && fromSelf(va, info, "o")) {
                    const auto callee = project_.vis.find(info.callee);
                    if (callee != project_.vis.end() && !callee->second.isConst && !callee->second.isStatic)
                        error(kv.first, n.id, what + "sur cet objet, elle n'appelle que des méthodes constantes ; « " + callee->second.member +
                                                     " » ne l'est pas. Rendez-la constante, ou appelez-la ailleurs.");
                } else if (n.type == kNodeBundle && info.block->input("o") && isObject(info.block->input("o")->type) && fromSelf(va, info, "o")) {
                    error(kv.first, n.id, what + "« Assembler » écrirait les attributs de cet objet.");
                } else if (!info.operators.empty()) {
                    const ObjectOperator* oo = objectOperator(info.block->id);
                    if (!oo || info.inputs.size() < 2) continue;
                    const PinDef& left = oo->swapped ? info.inputs[1] : info.inputs[0];
                    const auto op = project_.vis.find(info.operators.front());
                    if (op != project_.vis.end() && !op->second.isConst && fromSelf(va, info, left.id))
                        error(kv.first, n.id, what + "elle n'applique à cet objet que des opérateurs constants ; l'opérateur " + op->second.op + " de « " +
                                                     op->second.cls + " » (« " + op->second.member + " ») ne l'est pas. Rendez-le constant.");
                }
            }
        }
    }

    void checkOperators()
    {
        for (const auto& kv : project_.vis) {
            const Vi& vi = kv.second;
            // Une méthode ordinaire ne prend pas le nom de fonction d'un opérateur : elle se confondrait avec lui.
            const std::string fn = vi.function();
            const std::string word = "opérateur ";
            if (vi.isMember() && vi.role == kRoleMethod && !vi.isOperator() && startsWith(fn, word) && isOperatorSymbol(fn.substr(word.size())))
                error(kv.first, "", "« " + fn + " » est le nom de fonction des opérateurs " + fn.substr(word.size()) +
                                        " de la classe : donnez un autre nom à cette méthode.");
            if (!vi.isOperator()) continue;
            const ViInterface& i = result_.vis[kv.first].iface;
            const std::string what = "« " + vi.member + " » définit l'opérateur " + vi.op + " de « " + vi.cls + " »";
            const std::size_t before = result_.diagnostics.size();
            if (vi.isPrivate || vi.isProtected)
                error(kv.first, "", what + " : un opérateur est public, les blocs qui l'appliquent servent partout où passe un objet de sa classe. "
                                           "Rendez-la publique.");
            if (vi.isStatic)
                error(kv.first, "", what + " : un opérateur s'applique à l'objet de gauche, il n'est pas une méthode de classe. Faites-en une méthode de l'objet.");
            std::size_t ins = 0, outs = 0;
            bool inout = false, repeats = false;
            for (const Terminal& t : i.inputs) {
                inout = inout || t.inout;
                repeats = repeats || t.repeats;
                if (!t.inout) ++ins;
            }
            for (const Terminal& t : i.outputs) {
                repeats = repeats || t.repeats;
                if (!t.inout) ++outs;
            }
            if (inout)
                error(kv.first, "", what + " : un opérateur ne modifie pas ce qu'il reçoit. Faites de son entrée et sortie une simple entrée.");
            else if (repeats)
                error(kv.first, "", what + " : un opérateur n'a ni entrée ni sortie répétable.");
            else if (ins != 1)
                error(kv.first, "", what + " : un opérateur a une seule entrée, ce qui est à droite de l'opérateur (y dans x " + vi.op + " y) ; il en a " +
                                        std::to_string(ins) + ". L'objet de gauche est « Cet objet ».");
            else if (outs != 1)
                error(kv.first, "", what + " : un opérateur a une seule sortie, son résultat ; il en a " + std::to_string(outs) + ".");
            else if (const Terminal& out = operatorOutput(kv.first); !isConcrete(out.type))
                error(kv.first, "", what + " : sa sortie « " + out.name + " » a un type déclaré, pas « automatique » : les blocs qui l'appliquent le lisent "
                                           "avant d'analyser son diagramme.");
            else if ((vi.op == "==" || vi.op == "<") && out.type != Type::Bool)
                error(kv.first, "", what + " : il rend un booléen, vrai si " + (vi.op == "==" ? "les deux valeurs sont égales" : "x est avant y") +
                                        " ; sa sortie « " + out.name + " » est de type " + typeLabel(out.type) + ".");
            if (result_.diagnostics.size() != before || !isConcrete(operatorInput(kv.first).type)) badOperators_.insert(kv.first);
        }
    }

    // L'entrée et la sortie d'un opérateur (0.46) : les premières qui ne sont pas une entrée et sortie.
    const Terminal& operatorInput(const std::string& key)
    {
        static const Terminal none;
        for (const Terminal& t : result_.vis[key].iface.inputs)
            if (!t.inout) return t;
        return none;
    }
    const Terminal& operatorOutput(const std::string& key)
    {
        static const Terminal none;
        for (const Terminal& t : result_.vis[key].iface.outputs)
            if (!t.inout) return t;
        return none;
    }

    // Les blocs qui appliquent un opérateur d'une classe (0.46) : l'opérateur, ses entrées échangées (« Supérieur ? » : y < x),
    // son résultat nié (« Différent ? » : non x == y).
    struct ObjectOperator {
        std::string op;
        bool swapped = false;
        bool negated = false;
    };
    static const ObjectOperator* objectOperator(const std::string& block)
    {
        static const std::map<std::string, ObjectOperator> table{
            {"num.add", {"+", false, false}},  {"num.sub", {"-", false, false}}, {"num.mul", {"*", false, false}},
            {"num.div", {"/", false, false}},  {"cmp.eq", {"==", false, false}}, {"cmp.ne", {"==", false, true}},
            {"cmp.lt", {"<", false, false}},   {"cmp.gt", {"<", true, false}},   {"cmp.ge", {"<", false, true}},
            {"cmp.le", {"<", true, true}}};
        const auto it = table.find(block);
        return it == table.end() ? nullptr : &it->second;
    }

    // Le bloc qui applique un opérateur (0.46) : « Additionner » pour « + »… « Inférieur ? » pour « < ».
    static std::string operatorBlockName(const std::string& op)
    {
        const std::string word = operatorMemberName(op);
        return op == "==" || op == "<" ? word + " ?" : word;
    }

    // Les opérateurs op qu'offre un objet de la classe t (0.46) : ceux qu'elle définit, et ceux de ses ancêtres et de ses
    // interfaces qu'elle ne redéfinit pas, comme le C++ les voit avec les « using » de findUsings ; pas ceux dont la forme
    // a une erreur.
    std::vector<std::string> operatorsOf(const TypeInfo& t, const std::string& op) const
    {
        std::vector<std::string> out;
        std::vector<std::string> order{t.name};
        order.insert(order.end(), t.ancestors.begin(), t.ancestors.end());
        order.insert(order.end(), t.allInterfaces.begin(), t.allInterfaces.end());
        std::set<std::string> stems;
        for (const std::string& c : order) {
            const TypeInfo* ct = result_.findType(c);
            if (!ct) continue;
            for (const std::string& key : ct->members) {
                const Vi& m = project_.vis.at(key);
                if (!m.isOperator() || m.op != op || badOperators_.count(key) || !stems.insert(m.member).second) continue;
                out.push_back(key);
            }
        }
        return out;
    }

    // L'opérateur que le C++ choisit parmi ces surcharges pour une valeur du type arg (0.46) : celle dont l'entrée est de ce
    // type, sinon la seule qui l'accepte. Vide s'il n'y en a aucune, ou plusieurs : viable les dit alors.
    std::string chooseOperator(const std::vector<std::string>& candidates, Type arg, std::vector<std::string>& viable)
    {
        viable.clear();
        for (const std::string& key : candidates) {
            const Type p = operatorInput(key).type;
            if (p == arg) return key;
            if (accepts(arg, p)) viable.push_back(key);
        }
        return viable.size() == 1 ? viable.front() : std::string();
    }

    // Le bloc applique-t-il un opérateur d'une classe (0.46) ? Oui si son entrée de gauche reçoit un objet ; pour « Égal ? »
    // et « Différent ? », si sa classe a un opérateur == : sans lui, ils comparent les références, comme depuis la 0.41. Un
    // objet sur l'autre entrée seulement : typeObjectOperator dit l'erreur, sauf pour eux.
    bool appliesObjectOperator(const ViAnalysis& va, const NodeInfo& info, const Scope& scope, const ObjectOperator& oo) const
    {
        if (info.inputs.size() < 2) return false;
        const PinDef& leftPin = oo.swapped ? info.inputs[1] : info.inputs[0];
        const Type left = connectionOf(va, info.node->id, leftPin, scope).sourceType;
        if (!isObject(left)) {
            if (oo.op == "==") return false;
            for (const PinDef& pin : info.inputs)
                if (isObject(connectionOf(va, info.node->id, pin, scope).sourceType)) return true;
            return false;
        }
        if (oo.op != "==") return true;
        const TypeInfo* t = result_.findType(left);
        return t && !operatorsOf(*t, "==").empty();
    }

    // Un opérateur d'une classe (0.46) : l'objet de gauche applique celui de sa classe, choisi parmi ses surcharges d'après ce
    // que reçoit l'entrée de droite, comme le C++ le fait ; de gauche à droite pour « Additionner » et « Multiplier » à
    // plusieurs entrées, le résultat de chaque étape à gauche de la suivante. L'entrée de droite reçoit le type de l'entrée de
    // l'opérateur choisi, converti au besoin ; la sortie, ce qu'il rend (un booléen pour une comparaison).
    void typeObjectOperator(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Scope& scope, const ObjectOperator& oo)
    {
        const Node& n = *info.node;
        const std::string& name = info.block->name;
        const bool comparison = oo.op == "==" || oo.op == "<";
        info.generic = Type::Unknown;
        info.mapRank = 0;
        std::vector<const PinDef*> pins;
        for (const PinDef& pin : info.inputs) {
            InputInfo ii = connectionOf(va, n.id, pin, scope);
            ii.type = ii.sourceType;
            if (!ii.connected) error(vi.name, n.id, "L'entrée « " + pin.name + " » de « " + name + " » n'est pas câblée.", pin.id);
            info.in[pin.id] = ii;
            pins.push_back(&pin);
        }
        for (const PinDef& pin : info.outputs) info.out[pin.id] = comparison ? Type::Bool : Type::Unknown;
        // Chaque étape : l'entrée de gauche (nulle : le résultat de l'étape d'avant), puis celle de droite.
        std::vector<std::pair<const PinDef*, const PinDef*>> steps;
        if (oo.swapped) {
            steps.push_back({pins[1], pins[0]});
        } else {
            steps.push_back({pins[0], pins[1]});
            for (std::size_t k = 2; k < pins.size(); ++k) steps.push_back({nullptr, pins[k]});
        }
        Type left = info.in[steps[0].first->id].sourceType;
        if (!isObject(left)) {
            const InputInfo& li = info.in[steps[0].first->id];
            if (li.connected && isConcrete(left))
                error(vi.name, n.id,
                      oo.swapped ? "« " + name + " » sur des objets passe par l'opérateur < de leur classe, entrées échangées (y < x) : y reçoit " +
                                       typeLabel(left) + ", pas un objet. Câblez l'objet sur y, ou servez-vous d'un autre bloc de comparaison."
                                 : "« " + name + " » sur un objet applique l'opérateur " + oo.op + " de sa classe, l'objet à gauche : " +
                                       steps[0].first->name + " reçoit " + typeLabel(left) + ", pas un objet. Câblez l'objet sur " +
                                       steps[0].first->name + ".",
                      steps[0].first->id, li.wire);
            return;
        }
        Type result = Type::Unknown;
        for (std::size_t k = 0; k < steps.size(); ++k) {
            const PinDef& right = *steps[k].second;
            InputInfo& ri = info.in[right.id];
            if (k > 0) left = result;
            if (!isObject(left)) {
                if (isConcrete(left))
                    error(vi.name, n.id, "« " + name + " » sur des objets : ce que donnent ses entrées jusqu'à « " + right.name + " » est de type " +
                                             typeLabel(left) + ", pas un objet ; son opérateur " + oo.op + " ne s'applique pas. Faites la suite du calcul "
                                             "dans un autre bloc.",
                          right.id, ri.wire);
                return;
            }
            const TypeInfo* t = result_.findType(left);
            if (!t || !t->isClass) return;   // une classe qui a une erreur : déjà dit
            const std::vector<std::string> candidates = operatorsOf(*t, oo.op);
            if (candidates.empty()) {
                // Un opérateur qui a une erreur de forme n'est pas offert : le dire plutôt que son absence.
                std::string broken;
                for (const std::string& key : badOperators_)
                    if (project_.vis.at(key).op == oo.op && (project_.vis.at(key).cls == t->name || result_.derives(t->name, project_.vis.at(key).cls)))
                        broken = key;
                if (!broken.empty())
                    error(vi.name, n.id, "L'opérateur " + oo.op + " de « " + project_.vis.at(broken).cls + " » (« " + project_.vis.at(broken).member +
                                             " ») a une erreur : « " + name + " » ne peut pas l'appliquer. Voyez ce membre.");
                else
                    error(vi.name, n.id, "La classe « " + t->name + " » n'a pas d'opérateur " + oo.op + " : « " + name +
                                             " » ne s'applique pas à ses objets. Ajoutez-le sur sa carte, page des types (« Ajouter un opérateur »).");
                return;
            }
            if (!ri.connected || !isConcrete(ri.sourceType)) return;   // rien à choisir : déjà dit
            std::vector<std::string> viable;
            const std::string key = chooseOperator(candidates, ri.sourceType, viable);
            if (key.empty()) {
                std::vector<std::string> types, named;
                for (const std::string& c : candidates) types.push_back(typeLabel(operatorInput(c).type));
                for (const std::string& c : viable) named.push_back("« " + project_.vis.at(c).member + " » (" + typeLabel(operatorInput(c).type) + ")");
                error(vi.name, n.id,
                      !viable.empty() ? "Plusieurs surcharges de l'opérateur " + oo.op + " de « " + t->name + " » acceptent ce que reçoit « " + right.name +
                                            " » (" + typeLabel(ri.sourceType) + ") : " + join(named, ", ") + ". Convertissez-le au type de l'une d'elles."
                                      : "L'opérateur " + oo.op + " de « " + t->name + " » ne prend pas ce que reçoit « " + right.name + " » (" +
                                            typeLabel(ri.sourceType) + ") : il prend " + join(types, ", ou ") + ".",
                      right.id, ri.wire);
                return;
            }
            ri.type = operatorInput(key).type;
            ri.coerced = coercion(ri.sourceType, ri.type);
            result = operatorOutput(key).type;
            info.operators.push_back(key);
            if (std::find(va.callees.begin(), va.callees.end(), key) == va.callees.end()) va.callees.push_back(key);
            operatorCalls_.push_back({vi.name, n.id, key});
            if (key == vi.name || recursiveCalls_.count({vi.name, key}) || calledBack(vi.name, key))
                error(vi.name, n.id, "Appel récursif : « " + name + " » applique ici l'opérateur " + oo.op + " de « " + project_.vis.at(key).cls +
                                         " », qui revient à ce membre : un opérateur ne s'applique pas à lui-même, directement ou non.");
        }
        for (const PinDef& pin : info.outputs) info.out[pin.id] = comparison ? Type::Bool : result;
    }

    // Les opérateurs appliqués (0.46), une fois tous les VI analysés : celui qui a une erreur n'est pas déclaré dans sa classe,
    // il ne s'applique pas ; celui qui revient, de près ou de loin, au VI qui l'applique, non plus. Celui qu'applique un bloc
    // posé dans une tâche s'exécute dans son fil (taskCallees_, pour les variables partagées). Dans le cadre écarté d'une
    // désactivation, ce n'est qu'un avertissement, comme toute erreur qui s'y trouve.
    void checkOperatorCalls()
    {
        std::set<std::tuple<std::string, std::string, std::string>> seen;
        for (const OperatorCall& c : operatorCalls_) {
            if (!seen.insert({c.vi, c.node, c.key}).second) continue;   // « Additionner » à plusieurs entrées : une fois
            const Vi& m = project_.vis.at(c.key);
            const auto node = result_.vis[c.vi].nodes.find(c.node);
            const bool dead = node != result_.vis[c.vi].nodes.end() && node->second.dead;
            const std::string what = "l'opérateur " + m.op + " de « " + m.cls + " » (« " + m.member + " »)";
            std::string problem;
            if (c.key != c.vi && result_.hasErrors(c.key)) problem = "Ce bloc applique " + what + ", qui a des erreurs : voyez ce membre.";
            else if (c.key != c.vi && reaches(c.key, c.vi)) problem = "Appel récursif : ce bloc applique " + what + ", qui revient, de près ou de loin, à ce VI.";
            if (!problem.empty()) report(dead ? "warning" : "error", c.vi, c.node, "", "", dead ? "Code désactivé : " + problem : problem);
            if (operatorTaskNodes_[c.vi].count(c.node)) taskCallees_[c.vi].insert(c.key);
        }
    }

    // Le VI from mène-t-il au VI target, par ses appels, de près ou de loin ?
    bool reaches(const std::string& from, const std::string& target)
    {
        std::set<std::string> seen;
        std::vector<std::string> pending;
        pending.push_back(from);   // et non « pending{from} » : g++ 16 avertit, à tort, d'un texte rendu qui n'est pas du tas
        while (!pending.empty()) {
            const std::string at = pending.back();
            pending.pop_back();
            if (at == target) return true;
            if (!seen.insert(at).second || !result_.vis.count(at)) continue;
            for (const std::string& callee : result_.vis[at].callees) pending.push_back(callee);
        }
        return false;
    }

    // Matrices (0.19) : un bloc « matrix » (Additionner, Soustraire, Multiplier, Diviser, Opposé) qui reçoit
    // une matrice calcule par les opérateurs de flrt::Matrix, son expression telle quelle : A + B, A * v,
    // k * A, A + k. Chaque entrée garde ce qu'elle reçoit, un tableau à deux dimensions devenant une
    // matrice, un entier un flottant ; le résultat suit les règles du calcul matriciel, de gauche à droite,
    // et celles de MATLAB pour un nombre ajouté ou retranché : à chaque élément.
    bool receivesMatrix(const ViAnalysis& va, const NodeInfo& info, const Scope& scope) const
    {
        for (const PinDef& pin : info.inputs) {
            const InputInfo ii = connectionOf(va, info.node->id, pin, scope);
            if (ii.connected && ii.sourceType == Type::Matrix) return true;
        }
        return false;
    }

    void typeMatrixOperation(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Scope& scope)
    {
        const Node& n = *info.node;
        const std::string& op = info.block->id;
        const std::string& name = info.block->name;
        enum class Kind { None, Matrix, Number, Vector };
        Kind acc = Kind::None;
        bool failed = false;
        for (std::size_t k = 0; k < info.inputs.size(); ++k) {
            const PinDef& pin = info.inputs[k];
            InputInfo ii = connectionOf(va, n.id, pin, scope);
            if (!ii.connected) {
                error(vi.name, n.id, "L'entrée « " + pin.name + " » de « " + name + " » n'est pas câblée.", pin.id);
                failed = true;
                info.in[pin.id] = ii;
                continue;
            }
            const Type t = ii.sourceType;
            Kind kind = Kind::None;
            if (t == Type::Matrix || isTable(t)) {
                kind = Kind::Matrix;
                ii.type = Type::Matrix;
            } else if (isNumeric(t)) {
                kind = Kind::Number;
                ii.type = Type::F64;
            } else if (t.rank == 1 && isRealBase(t.base)) {
                kind = Kind::Vector;
                ii.type = Type(Base::F64, 1);
            }
            if (isConcrete(t) && kind == Kind::None) {
                error(vi.name, n.id,
                      "« " + name + " » calcule ici sur des matrices : " + inputName(info, pin) + " reçoit " + typeLabel(t) +
                          (t.base == Base::Complex ? ", et il n'y a pas de matrice de complexes." : ", qui ne s'y combine pas."),
                      pin.id, ii.wire);
                failed = true;
            }
            if (kind != Kind::None) ii.coerced = ii.sourceType != ii.type;
            info.in[pin.id] = ii;
            if (failed || kind == Kind::None) continue;
            // Ce que donne l'opération jusqu'à cette entrée.
            const bool matrices = acc == Kind::Matrix && kind == Kind::Matrix;
            std::string refused;
            if (op == "num.add" || op == "num.sub") {
                if (kind == Kind::Vector || acc == Kind::Vector)
                    refused = "« " + name + " » une matrice et un tableau : il faut deux matrices de mêmes dimensions, ou une matrice et un nombre. "
                              "Pour un calcul élément par élément, convertissez la matrice en tableau (« Matrice en tableau »).";
                else if (kind == Kind::Matrix || acc == Kind::Matrix) acc = Kind::Matrix;
                else acc = Kind::Number;
            } else if (op == "num.neg") {
                acc = kind;
            } else if (op == "num.div") {
                if (k == 0 && kind != Kind::Matrix)
                    refused = "« Diviser » ne divise une matrice que par un nombre : x doit être la matrice.";
                else if (k == 1 && kind != Kind::Number)
                    refused = "« Diviser » ne divise une matrice que par un nombre (y reçoit " + typeLabel(t) + ").";
                else acc = Kind::Matrix;
            } else {   // num.mul : de gauche à droite
                if (acc == Kind::None) acc = kind;
                else if (matrices || (acc == Kind::Matrix && kind == Kind::Number) || (acc == Kind::Number && kind == Kind::Matrix)) acc = Kind::Matrix;
                else if (acc == Kind::Number && kind == Kind::Number) acc = Kind::Number;
                else if (acc == Kind::Matrix && kind == Kind::Vector) acc = Kind::Vector;
                else
                    refused = std::string("« Multiplier » : ") + (acc == Kind::Vector ? "un vecteur se multiplie à droite d'une matrice (A × v), pas à gauche." : "un nombre et un tableau ne se multiplient pas ici, où l'on calcule sur des matrices.");
            }
            if (!refused.empty()) {
                error(vi.name, n.id, refused, pin.id, ii.wire);
                failed = true;
            }
        }
        info.generic = Type::Matrix;
        info.mapRank = 0;
        const Type result = failed ? Type::Unknown
                            : acc == Kind::Vector ? Type(Base::F64, 1)
                            : acc == Kind::Number ? Type::F64
                                                  : Type::Matrix;
        for (const PinDef& pin : info.outputs) info.out[pin.id] = result;
    }

    // Une matrice ne forme pas de tableau (0.19) : un bloc qui en ferait un tableau de matrices est refusé. Une image
    // (0.50) non plus, ni un son (0.52).
    // Un dictionnaire que lisent et écrivent les blocs JSON (0.56) : des clés chaînes, des valeurs simples ou leurs tableaux.
    static bool isPlainDict(Type t)
    {
        return isDict(t) && t.rank == 0 && t.key == Base::String && t.itemRank <= 2 &&
               (t.item == Base::Bool || t.item == Base::I32 || t.item == Base::F64 || t.item == Base::String);
    }

    // Le bloc a-t-il une broche de file d'attente ou de notificateur générique (0.33), de dictionnaire générique (0.56) ?
    static bool carriesItems(const NodeInfo& info)
    {
        for (const std::vector<PinDef>* side : {&info.inputs, &info.outputs})
            for (const PinDef& pin : *side)
                if (hasItem(pin.type) && isGenericBase(pin.type.item)) return true;
        return false;
    }
    static bool carriesDicts(const NodeInfo& info)
    {
        for (const std::vector<PinDef>* side : {&info.inputs, &info.outputs})
            for (const PinDef& pin : *side)
                if (isDict(pin.type) && isGenericBase(pin.type.item)) return true;
        return false;
    }

    void refuseMatrixArrays(const Vi& vi, NodeInfo& info)
    {
        bool found = false, images = false, sounds = false, dicts = false;
        for (auto& kv : info.out) {
            if (kv.second.base == Base::Matrix && kv.second.rank > 0) found = true;
            if (kv.second.base == Base::Image && kv.second.rank > 0) images = true;
            if (kv.second.base == Base::Sound && kv.second.rank > 0) sounds = true;
            if (kv.second.base == Base::Dict && kv.second.rank > 0) dicts = true;
        }
        for (auto& kv : info.in) {
            if (kv.second.type.base == Base::Matrix && kv.second.type.rank > 0) found = true;
            if (kv.second.type.base == Base::Image && kv.second.type.rank > 0) images = true;
            if (kv.second.type.base == Base::Sound && kv.second.type.rank > 0) sounds = true;
            if (kv.second.type.base == Base::Dict && kv.second.type.rank > 0) dicts = true;
        }
        if (!found && !images && !sounds && !dicts) return;
        if (dicts)   // un dictionnaire (0.56)
            error(vi.name, info.node->id,
                  "Un dictionnaire ne forme pas de tableau : « " + info.block->name +
                      " » en ferait un tableau de dictionnaires. Un cluster qui contient un dictionnaire, lui, forme des tableaux.");
        else if (images)
            error(vi.name, info.node->id,
                  "Une image ne forme pas de tableau : « " + info.block->name + " » en ferait un tableau d'images.");
        else if (sounds)
            error(vi.name, info.node->id, "Un son ne forme pas de tableau : « " + info.block->name + " » en ferait un tableau de sons.");
        else
            error(vi.name, info.node->id,
                  "Une matrice ne forme pas de tableau : « " + info.block->name +
                      " » en ferait un tableau de matrices. Convertissez-la en tableau (« Matrice en tableau ») si besoin.");
        for (auto& kv : info.out) kv.second = Type::Unknown;
    }

    void typeBlock(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Scope& scope)
    {
        const Node& n = *info.node;
        // Un opérateur d'une classe (0.46) : l'objet que reçoit l'entrée de gauche applique celui de sa classe.
        if (const ObjectOperator* oo = objectOperator(info.block->id); oo && appliesObjectOperator(va, info, scope, *oo)) {
            typeObjectOperator(vi, va, info, scope, *oo);
            return;
        }
        if (info.block->matrix && receivesMatrix(va, info, scope)) {
            typeMatrixOperation(vi, va, info, scope);
            return;
        }
        // Entrées : connexions, puis résolution de T, la variable de type que partagent les broches
        // génériques du bloc. Une broche « any[] » lie T à l'élément du tableau câblé.
        Type generic = Type::Unknown;
        bool hasGeneric = false;
        bool numeric = false;
        bool conflict = false;
        // Une entrée générique reçoit le type T d'un VI générique (0.55), dans l'analyse de ce VI lui-même : ce qui en sort
        // dépend de T, et reste générique ; ses instances le disent.
        bool symbolic = false;
        // Élément par élément (« map », 0.15) : une entrée simple reçoit aussi un tableau, dont chaque
        // élément est traité comme la valeur attendue ; la sortie est un tableau de même forme. Les
        // tableaux reçus ont tous le même nombre de dimensions : extra le dit, entrée par entrée. Depuis
        // la 0.16, l'élément peut être un booléen ou une chaîne, quand la broche l'admet (elementFits).
        const bool mapped = info.block->map;
        // Nombres complexes (0.17) : un bloc « complex » qui reçoit un complexe sur une broche flottante
        // ou numérique calcule en complexes ; ses broches flottantes, entrées et sorties, le deviennent.
        const bool complexOk = info.block->complex;
        bool complexArrived = false;
        bool unordered = false;   // un complexe sur un bloc « ordered » : signalé
        std::map<std::string, int> extra;
        std::map<std::string, Type> own;   // entrées qui ont leur propre type (« own », 0.23) : ce qu'elles ont reçu
        std::set<std::string> badRank;   // entrées dont le tableau n'a pas le nombre de dimensions des autres : déjà signalées
        int mapRank = 0;
        // Toutes les entrées génériques attendent-elles la même chose (deux valeurs, deux tableaux) ?
        bool symmetric = true;
        Type genericFrom = Type::Unknown;   // ce qu'a reçu, tel quel, la première entrée qui a fixé T
        int genericRank = -1;
        for (const PinDef& pin : info.inputs) {
            if (!isGeneric(pin.type) || pin.own) continue;
            // Une file d'attente générique (0.33), un dictionnaire (0.56) n'attendent pas la même chose qu'une valeur.
            if (hasItem(pin.type) || isDict(pin.type)) symmetric = false;
            if (genericRank >= 0 && pin.type.rank != genericRank) symmetric = false;
            genericRank = pin.type.rank;
        }
        // Dictionnaires (0.56) : la clé K, seconde variable de type des blocs de la famille Dictionnaire, et leurs valeurs. Un
        // dictionnaire câblé les fixe l'une et l'autre : les clés et les valeurs que reçoivent les autres entrées s'y convertissent,
        // comme une valeur qu'on range dans un tableau. Sans dictionnaire câblé, la clé vient de l'entrée de clé, les valeurs de
        // celle des valeurs, et le dictionnaire qui sort est de ces types.
        Base key = Base::Unknown;
        bool keyFixed = false, valueFixed = false, keyConflict = false;
        for (const PinDef& pin : info.inputs) {
            if (!isDict(pin.type) || valueFixed) continue;
            const InputInfo ii = connectionOf(va, n.id, pin, scope);
            const Type got = ii.sourceType;
            if (!ii.connected || !isDict(got) || !isConcrete(got)) continue;
            if (pin.type.key == Base::Key && !keyFixed) {
                key = got.key;
                keyFixed = true;
            }
            if (isGenericBase(pin.type.item) && got.itemRank >= pin.type.itemRank) {
                generic = got.itemType().withRank(got.itemRank - pin.type.itemRank);
                genericFrom = got;
                valueFixed = true;
            }
        }
        // Le type d'une broche générique, T connu : T, un tableau de T, une file d'attente de T (0.33), un dictionnaire de clés K
        // vers des T (0.56).
        // Dans l'analyse d'un VI générique (0.55), un dictionnaire dont la clé ou les valeurs dépendent de T est lui-même T.
        const auto instantiate = [&](Type declared, Type t) {
            if (hasItem(declared)) return Type(declared.base, t.withRank(t.rank + declared.itemRank));
            if (isDict(declared)) {
                const Base k = declared.key == Base::Key ? key : declared.key;
                if (isGenericBase(t.base) || (k == Base::Unknown && symbolic)) return Type::Any;
                return k == Base::Unknown ? Type::Unknown : Type::dict(k, t.withRank(t.rank + declared.itemRank));
            }
            return t.withRank(t.rank + declared.rank);
        };
        for (const PinDef& pin : info.inputs) {
            InputInfo ii = connectionOf(va, n.id, pin, scope);
            if (!ii.connected && !ii.hasDefault)
                error(vi.name, n.id, "L'entrée « " + pin.name + " » de « " + info.block->name + " » n'est pas câblée.", pin.id);
            Type received = ii.sourceType;   // ce que voit la broche : l'élément d'un tableau reçu élément par élément
            // Une session d'instrument (0.30) ne passe que par les broches qui l'attendent : un bloc générique
            // (Sélectionner, Afficher, Construire un tableau…) la copierait sans savoir ce qu'elle est. De même
            // une file d'attente, un notificateur ou un jeton d'arrêt (0.33), hors d'une broche qui les attend.
            if (ii.connected && received.base == Base::Instrument && isGeneric(pin.type)) {
                error(vi.name, n.id,
                      "« " + info.block->name + " » ne prend pas de session d'instrument : seuls les blocs de la famille Instruments s'en servent.",
                      pin.id, ii.wire);
                conflict = true;
                received = Type::Unknown;
            } else if (ii.connected && isReference(received) && isGeneric(pin.type) && !hasItem(pin.type)) {
                error(vi.name, n.id,
                      "« " + info.block->name + " » ne prend pas " + ofReference(received.base) + " : seuls les blocs de la famille " +
                          (needsLink(received)     ? "Liaisons"
                           : needsWeb(received)    ? "Web"
                           : needsSystem(received) ? "Système"
                           : needsVideo(received)  ? "Vidéo"
                           : needsBle(received)    ? "Bluetooth"
                                                   : "Synchronisation") +
                          " s'en servent.",
                      pin.id, ii.wire);
                conflict = true;
                received = Type::Unknown;
            }
            // Une matrice sur une entrée de tableau générique : son tableau à deux dimensions, converti (0.19).
            if (received == Type::Matrix && isGeneric(pin.type) && pin.type.rank >= 1) received = Type(Base::F64, 2);
            // Une matrice sur une entrée de nombre d'un bloc qui ne calcule pas sur des matrices : élément par
            // élément, son tableau, converti, s'il s'applique à des tableaux (« Sinus » d'une matrice) ; de même
            // sur l'entrée quelconque d'un tel bloc (« Égal élément par élément ? »).
            const bool numberPin = pin.type.base == Base::Num || isNumeric(pin.type) || pin.type == Type::Complex;
            if (received == Type::Matrix && ii.connected && (numberPin || (mapped && pin.type == Type::Any))) {
                if (mapped) {
                    received = Type(Base::F64, 2);
                } else {
                    error(vi.name, n.id,
                          "« " + info.block->name + " » ne s'applique pas à une matrice. Pour un calcul sur chacun de ses éléments, convertissez-la en tableau (« Matrice en tableau »).",
                          pin.id, ii.wire);
                    conflict = true;
                    received = Type::Unknown;
                }
            }
            // Seule une entrée déclarée valeur simple s'applique élément par élément ; une entrée déclarée
            // tableau reçoit son tableau entier (0.26).
            if (mapped && pin.type.rank == 0 && ii.connected && isConcrete(received) && received.rank > 0 &&
                elementFits(pin.type, received.base, complexOk)) {
                if (mapRank == 0) mapRank = received.rank;
                if (received.rank != mapRank) {
                    error(vi.name, n.id,
                          "Les tableaux câblés sur « " + info.block->name + " » doivent avoir le même nombre de dimensions (" +
                              std::to_string(mapRank) + " et " + std::to_string(received.rank) + " reçus).",
                          pin.id, ii.wire);
                    conflict = true;
                    badRank.insert(pin.id);
                    received = Type::Unknown;
                } else {
                    extra[pin.id] = received.rank;
                    received = received.withRank(0);
                }
            }
            if (complexOk && pin.type.base == Base::F64 && pin.type.rank == 0 && ii.connected && received == Type::Complex)
                complexArrived = true;
            if (pin.own && isGeneric(pin.type)) {
                // Son propre type : ce qu'elle reçoit, sans l'accorder aux autres entrées du bloc.
                if (ii.connected && isConcrete(received)) {
                    // Une broche « int » (0.39) : un flottant, une énumération y deviennent un entier de 32 bits.
                    if (pin.integer && (isFloatBase(received.base) || received.base == Base::Enum)) received = Type(Base::I32, received.rank);
                    const bool fits = received.rank >= pin.type.rank && (pin.type.base != Base::Num || isNumeric(received.withRank(0)));
                    // « Vers l'énumération » (0.39) cherche une valeur d'après un entier, ou d'après un nom.
                    const bool wanted = n.type != kNodeToEnum || isInteger(received) || received == Type::String;
                    if (fits && wanted) own[pin.id] = received;
                    else if (!wanted)
                        error(vi.name, n.id,
                              "Types incompatibles sur " + inputName(info, pin) + " : attendu un entier ou une chaîne, reçu " + typeLabel(received) + ".",
                              pin.id, ii.wire);
                    else mismatch(vi, info, pin, pin.type, received, ii.wire);
                }
            } else if (isDict(pin.type)) {
                // Un dictionnaire (0.56) : ses types ont été lus plus haut ; autre chose qu'un dictionnaire n'y va pas.
                hasGeneric = hasGeneric || isGenericBase(pin.type.item);
                if (ii.connected && isGenericBase(received.base)) symbolic = true;   // T d'un VI générique (0.55)
                if (ii.connected && isConcrete(received) && !isDict(received)) {
                    mismatch(vi, info, pin, pin.type, received, ii.wire);
                    conflict = true;
                }
            } else if (pin.type.base == Base::Key) {
                // La clé d'un dictionnaire (0.56) : une chaîne ou un entier. Un dictionnaire câblé l'a fixée : ce qu'elle reçoit s'y
                // convertit, vérifié plus bas.
                if (ii.connected && isGenericBase(received.base)) symbolic = true;   // T d'un VI générique (0.55)
                if (!keyFixed && ii.connected && isConcrete(received)) {
                    const Type k = received.rank == pin.type.rank ? received.withRank(0) : Type::Unknown;
                    if (k == Type::Unknown || !isKeyBase(k.base)) {
                        error(vi.name, n.id,
                              "Types incompatibles sur " + inputName(info, pin) +
                                  (pin.type.rank > 0 ? " : attendu un tableau de chaînes ou d'entiers (les clés d'un dictionnaire), reçu "
                                                     : " : attendu une chaîne ou un entier (la clé d'un dictionnaire), reçu ") +
                                  typeLabel(received) + "." +
                                  (isFloatBase(k.base) || k.base == Base::Enum
                                       ? std::string(pin.type.rank > 0 ? " Convertissez-les" : " Convertissez-la") + " d'abord en entier (« Vers entier (I32) »), ou en chaîne."
                                       : ""),
                              pin.id, ii.wire);
                        keyConflict = true;
                    } else if (key == Base::Unknown) {
                        key = k.base;
                    } else if (key != k.base) {
                        const Type u = unify(Type(key), k);
                        if (isKeyBase(u.base)) {
                            key = u.base;
                        } else {
                            mismatch(vi, info, pin, Type(key, pin.type.rank), received, ii.wire);
                            keyConflict = true;
                        }
                    }
                }
            } else if (isGeneric(pin.type)) {
                hasGeneric = true;
                if (genericPart(pin.type).base == Base::Num) numeric = true;
                if (ii.connected && isGenericBase(received.base) && !hasItem(received)) symbolic = true;
                // Les valeurs d'un dictionnaire câblé (0.56) ont fixé T : cette entrée s'y convertit, vérifiée plus bas.
                if (!valueFixed && ii.connected && isConcrete(received)) {
                    const Type source = received;
                    // Ce que la broche dit de T : ce qu'elle reçoit, moins ses dimensions déclarées ; pour une file
                    // d'attente ou un notificateur (0.33), le type de leurs éléments, s'ils sont de la même nature.
                    Type bound = Type::Unknown;
                    if (hasItem(pin.type)) {
                        if (source.base == pin.type.base && source.itemRank >= pin.type.itemRank)
                            bound = source.itemType().withRank(source.itemRank - pin.type.itemRank);
                    } else if (!isReference(source) && source.rank >= pin.type.rank) {
                        bound = source.withRank(source.rank - pin.type.rank);
                    }
                    // Sur une broche numérique, une énumération (0.39) vaut son entier ; sur une broche « int », un
                    // flottant devient un entier de 32 bits, comme quand les blocs de bits ne prenaient que lui.
                    if (genericPart(pin.type).base == Base::Num && bound.base == Base::Enum) bound = Type(Base::I32, bound.rank);
                    if (pin.integer && isFloatBase(bound.base)) bound = Type(Base::I32, bound.rank);
                    // Un bloc qui ne lit ou n'écrit que des valeurs simples (INI, JSON) connaît l'entier de 32 bits et
                    // le double : un entier plus étroit y passe en 32 bits, un flottant simple en double (0.39).
                    if (info.block->scalar || info.block->plain) {
                        if (isNarrowBase(bound.base)) bound = Type(Base::I32, bound.rank);
                        else if (bound.base == Base::F32) bound = Type(Base::F64, bound.rank);
                    }
                    const bool numberOk = isNumeric(bound) || (complexOk && bound == Type::Complex);
                    if (bound == Type::Unknown || (genericPart(pin.type).base == Base::Num && !numberOk)) {
                        mismatch(vi, info, pin, pin.type, source, ii.wire);
                        conflict = true;
                    } else if (bound.base == Base::Dict && (carriesItems(info) || carriesDicts(info))) {
                        // Un dictionnaire (0.56) ne va ni dans une file d'attente, ni dans un notificateur, ni dans un autre
                        // dictionnaire : un cluster qui le contient, si.
                        error(vi.name, n.id,
                              std::string(carriesDicts(info) ? "Les valeurs d'un dictionnaire ne sont pas des dictionnaires"
                                                             : "Une file d'attente ou un notificateur ne transporte pas de dictionnaire") +
                                  " : placez-le dans un cluster.",
                              pin.id, ii.wire);
                        conflict = true;
                    } else if (info.block->plain && isDict(bound) && !isPlainDict(bound)) {
                        // Un dictionnaire (0.56) s'écrit en JSON comme un objet : des noms, qui sont des chaînes, et des valeurs
                        // simples, ou leurs tableaux.
                        error(vi.name, n.id,
                              bound.key != Base::String
                                  ? "Un dictionnaire s'écrit en JSON comme un objet, dont les noms sont des chaînes : ses clés doivent être des chaînes, non des entiers" +
                                        typeLabel(Type(bound.key)).substr(std::string("entier").size()) + "."
                                  : "Un dictionnaire s'écrit en JSON comme un objet, dont les valeurs sont des chaînes, des flottants, des entiers ou des "
                                    "booléens, ou leurs tableaux d'une ou deux dimensions : pas des valeurs de type " + typeLabel(bound.itemType()) + ".",
                              pin.id, ii.wire);
                        conflict = true;
                    } else if ((info.block->scalar || info.block->plain) && !(info.block->plain && isPlainDict(bound)) &&
                               (bound.rank > (info.block->plain ? 2 : 0) || (bound.base != Base::Bool && bound.base != Base::I32 &&
                                                                              bound.base != Base::F64 && bound.base != Base::String))) {
                        // Un bloc qui ne lit ou n'écrit que des valeurs simples (0.31, fichiers INI), et leurs
                        // tableaux (0.32, JSON).
                        error(vi.name, n.id,
                              "Types incompatibles sur " + inputName(info, pin) + " : attendu une chaîne, un flottant, un entier ou un booléen" +
                                  (info.block->plain ? ", ou un tableau d'une ou deux dimensions de l'un d'eux" : "") + ", reçu " +
                                  typeLabel(source) + "." +
                                  // Un entier qui ne tient pas dans 32 bits signés (0.39) : à convertir d'abord.
                                  (isIntegerBase(bound.base)
                                       ? " Un entier s'y écrit sur 32 bits, signé : convertissez celui-ci (« Vers entier (I32) », ou « Vers flottant (DBL) »)."
                                       : ""),
                              pin.id, ii.wire);
                        conflict = true;
                    } else if (info.block->ordered && (bound.base == Base::Complex || bound.base == Base::Cluster || bound.base == Base::Image ||
                                                       bound.base == Base::Sound || bound.base == Base::Dict)) {
                        // Un bloc qui range ses valeurs : les complexes n'ont pas d'ordre, les clusters (0.38) non
                        // plus, ni les images (0.50), ni les sons (0.52), ni les dictionnaires (0.56). Dit une fois par bloc.
                        if (!unordered)
                            error(vi.name, n.id,
                                  "« " + info.block->name + " » ne s'applique pas à des " +
                                      (bound.base == Base::Image     ? "images : elles n'ont pas d'ordre."
                                       : bound.base == Base::Sound   ? "sons : ils n'ont pas d'ordre."
                                       : bound.base == Base::Cluster ? "clusters : ils n'ont pas d'ordre."
                                       : bound.base == Base::Dict    ? "dictionnaires : ils n'ont pas d'ordre."
                                                                     : "complexes : ils n'ont pas d'ordre."),
                                  pin.id, ii.wire);
                        unordered = true;
                        conflict = true;
                    } else if (generic == Type::Unknown) {
                        generic = bound;
                        genericFrom = ii.sourceType;
                    } else {
                        const Type u = unifyTypes(generic, bound);
                        if (u == Type::Unknown) {
                            // Ce que cette entrée devrait recevoir pour s'accorder avec les précédentes.
                            const Type expected = instantiate(pin.type, generic);
                            // Un tableau reçu élément par élément se nomme tel qu'il a été câblé.
                            const bool asWired = mapped && genericFrom.rank + ii.sourceType.rank > 0;
                            if (symmetric)
                                error(vi.name, n.id,
                                      std::string("Types incompatibles : les entrées de ce bloc doivent être de même nature (") +
                                          typeLabel(asWired ? genericFrom : expected) + " et " + typeLabel(asWired ? ii.sourceType : source) + " reçus).",
                                      pin.id, ii.wire);
                            else mismatch(vi, info, pin, expected, source, ii.wire);
                            conflict = true;
                        } else {
                            generic = u;
                        }
                    }
                }
            }
            info.in[pin.id] = ii;
        }
        if (conflict) generic = Type::Unknown;
        else if (symbolic && !valueFixed) generic = numeric ? Type::Num : Type::Any;   // T d'un VI générique (0.55)
        else if (hasGeneric && generic == Type::Unknown && numeric)
            generic = info.block->integer ? Type::I32 : Type::F64;   // un bloc numérique travaille en flottant par défaut, un bloc de bits en entier
        // En complexes : le type générique numérique aussi, quand le complexe est arrivé par une broche flottante.
        const bool complexMode = complexOk && !conflict && (complexArrived || generic.base == Base::Complex);
        if (complexMode && numeric && isRealBase(generic.base)) generic = Type(Base::Complex, generic.rank);
        info.generic = generic;
        if (keyConflict || conflict) key = Base::Unknown;
        info.key = key;

        const auto resolved = [&](Type declared) {
            if (complexMode && declared.base == Base::F64) return Type(Base::Complex, declared.rank);
            // La clé d'un dictionnaire (0.56), ou un tableau de clés ; un dictionnaire dont seule la clé est générique.
            if (declared.base == Base::Key)
                return key != Base::Unknown ? Type(key, declared.rank) : symbolic && !conflict ? Type(Base::Any, declared.rank) : Type::Unknown;
            if (isDict(declared) && !isGenericBase(declared.item))
                return declared.key != Base::Key ? declared : key == Base::Unknown ? Type::Unknown : Type::dict(key, declared.itemType());
            if (!isGeneric(declared)) return declared;
            return generic == Type::Unknown ? Type::Unknown : instantiate(declared, generic);
        };
        for (const PinDef& pin : info.inputs) {
            InputInfo& ii = info.in[pin.id];
            if (pin.own && isGeneric(pin.type)) {
                const auto it = own.find(pin.id);
                ii.type = it == own.end() ? Type::Unknown : it->second;
            } else {
                ii.type = resolved(pin.type);
            }
            // Un tableau reçu élément par élément : la broche en attend un de même forme, de son type.
            if (const auto it = extra.find(pin.id); it != extra.end() && isConcrete(ii.type)) ii.type = ii.type.withRank(it->second);
            if (badRank.count(pin.id) || !ii.connected || !isConcrete(ii.sourceType) || !isConcrete(ii.type)) continue;
            if (!accepts(ii.sourceType, ii.type)) mismatch(vi, info, pin, ii.type, ii.sourceType, ii.wire);
            else ii.coerced = coercion(ii.sourceType, ii.type);
        }
        info.mapRank = conflict ? 0 : mapRank;
        for (const PinDef& pin : info.outputs) {
            const Type t = info.represented != Type::Unknown ? info.represented : resolved(pin.type);   // une constante typée (0.39)
            info.out[pin.id] = info.mapRank > 0 && isConcrete(t) ? t.withRank(t.rank + info.mapRank) : t;
        }
        refuseMatrixArrays(vi, info);
    }

    // Cas d'une condition sur un entier ou une chaîne : chacun a ses valeurs, un seul est le cas par
    // défaut, et aucune valeur ne mène à deux cas.
    void checkCases(const Vi& vi, const NodeInfo& info)
    {
        const Node& n = *info.node;
        if (n.props.has("selector")) {
            const std::string declared = n.props["selector"].asString();
            if (declared != "bool" && declared != "int" && declared != "string" && declared != "enum")
                error(vi.name, n.id, "Le sélecteur de la condition (« selector ») est « bool », « int », « string » ou « enum ».");
        }
        if (info.caseKind == CaseKind::Enum) {
            // Sur une énumération (0.39) : chaque cas porte des valeurs de l'énumération, par leur identifiant ; aucune
            // ne mène à deux cas ; et le cas par défaut n'est demandé que si une valeur n'a pas le sien.
            const std::string asked = n.props["type"].asString();
            const TypeInfo* t = isTypeName(asked) ? result_.findType(asked) : nullptr;
            if (!t || !t->isEnum) {
                error(vi.name, n.id,
                      asked.empty() ? "La condition aiguille sur une énumération, sans dire laquelle : choisissez-la dans ses propriétés."
                      : t           ? "« " + asked + " » est un cluster : une condition aiguille sur une énumération, pas sur un cluster."
                                    : "La condition aiguille sur une énumération que le projet n'a pas : « " + asked + " ».");
                return;
            }
            std::size_t defaults = 0;
            std::set<std::string> seen;
            for (std::size_t f = 0; f < n.frames.size(); ++f) {
                const Diagram& frame = n.frames[f];
                defaults += frame.isDefault ? 1 : 0;
                if (frame.values.size() == 0 && !frame.isDefault)
                    error(vi.name, n.id, "Le cas n° " + std::to_string(f + 1) + " de la condition n'a aucune valeur.");
                for (const Json& v : frame.values.items()) {
                    const ValueInfo* value = v.isString() ? t->value(v.asString()) : nullptr;
                    if (!value) {
                        error(vi.name, n.id, "Le cas n° " + std::to_string(f + 1) + " de la condition porte une valeur que l'énumération « " + t->name +
                                                 " » n'a pas, ou n'a plus (" + v.dumpInline() + ") : retirez-la du cas.");
                        continue;
                    }
                    if (!seen.insert(value->id).second) error(vi.name, n.id, "La valeur « " + value->name + " » mène à deux cas de la condition.");
                }
            }
            if (defaults > 1) error(vi.name, n.id, "La condition a plusieurs cas par défaut : un seul peut l'être.");
            if (defaults == 0) {
                std::vector<std::string> missing;
                for (const ValueInfo& v : t->values)
                    if (!seen.count(v.id)) missing.push_back("« " + v.name + " »");
                if (!missing.empty())
                    error(vi.name, n.id, "La condition n'a de cas ni pour " + join(missing, ", ") + " (énumération « " + t->name +
                                             " »), ni par défaut : donnez-leur un cas, ou ajoutez un cas par défaut.");
            }
            return;
        }
        if (info.caseKind == CaseKind::Bool) {
            bool valued = false;
            for (const Diagram& frame : n.frames) valued = valued || frame.values.size() > 0 || frame.isDefault;
            if (n.frames.size() != 2 || valued) error(vi.name, n.id, "Une condition sur un booléen a deux cas, Vrai et Faux.");
            return;
        }
        std::size_t defaults = 0;
        bool mixed = false;
        std::set<std::string> seen;
        for (std::size_t f = 0; f < n.frames.size(); ++f) {
            const Diagram& frame = n.frames[f];
            defaults += frame.isDefault ? 1 : 0;
            if (frame.values.size() == 0 && !frame.isDefault)
                error(vi.name, n.id, "Le cas n° " + std::to_string(f + 1) + " de la condition n'a aucune valeur.");
            for (const Json& v : frame.values.items()) {
                const bool ok = info.caseKind == CaseKind::String ? v.isString() : (v.isNumber() && v.asNumber() == static_cast<double>(v.asInt(0)));
                if (!ok) {
                    if (v.isString() || v.isNumber()) {
                        if (v.isNumber() && info.caseKind == CaseKind::Int)
                            error(vi.name, n.id, "La valeur " + caseValueText(v) + " d'un cas de la condition n'est pas un entier (32 bits).");
                        else mixed = true;
                    } else {
                        error(vi.name, n.id, "Une valeur d'un cas de la condition n'est ni un entier ni une chaîne.");
                    }
                    continue;
                }
                if (!seen.insert(v.dumpInline()).second)
                    error(vi.name, n.id, "La valeur " + caseValueText(v) + " mène à deux cas de la condition.");
            }
        }
        if (mixed) error(vi.name, n.id, "Les cas de la condition mêlent des entiers et des chaînes : le sélecteur est l'un ou l'autre.");
        if (defaults == 0)
            error(vi.name, n.id, "La condition n'a pas de cas par défaut : il en faut un quand le sélecteur est un entier ou une chaîne.");
        else if (defaults > 1) error(vi.name, n.id, "La condition a plusieurs cas par défaut : un seul peut l'être.");
    }

    void typeStructure(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Scope& scope)
    {
        const Node& n = *info.node;
        const std::string what = structureName(info.kind);

        // Sur une boucle, un tunnel peut indexer : un élément du tableau par itération en entrée, un
        // tableau de toutes les valeurs en sortie.
        const bool isLoop = fl::isLoop(info.kind);
        bool indexedInput = false;   // un tableau indexé fixe à lui seul le nombre d'itérations d'une boucle For
        for (const Tunnel& t : n.tunnels)
            if (isLoop && t.indexing && t.kind == "in" && scope.incoming.count(n.id + "\n" + t.id)) indexedInput = true;
        if (info.kind == NodeKind::Case) checkCases(vi, info);
        if (info.kind == NodeKind::Event) checkEvents(vi, va, info);

        // a. Face extérieure : ce qui arrive sur le bord gauche.
        for (const PinDef& pin : info.inputs) {
            InputInfo ii = connectionOf(va, n.id, pin, scope);
            const bool isCount = pin.id == kPinCount;
            if (pin.id == kPinToken && info.kind == NodeKind::Task) {
                // Le jeton d'arrêt d'une tâche (0.33) : facultatif, et rien d'autre qu'un jeton. Non câblée, la
                // broche n'a pas de type : un projet sans jeton d'arrêt n'en voit nulle part (usesStopTokens).
                ii.type = ii.connected ? Type::Stop : Type::Unknown;
                if (ii.connected && isConcrete(ii.sourceType) && ii.sourceType != Type::Stop)
                    error(vi.name, n.id,
                          "Types incompatibles sur le jeton d'arrêt de la tâche : attendu un jeton d'arrêt (« Obtenir un jeton d'arrêt »), reçu " +
                              typeLabel(ii.sourceType) + ".",
                          pin.id, ii.wire);
            } else if (pin.id == kPinLock && info.kind == NodeKind::Exclusive) {
                // Le verrou d'une section exclusive (0.33) : un verrou, un sémaphore dont elle tient une place, ou un
                // verrou lecteurs-écrivain (0.34), qu'elle tient pour écrire ou pour lire. Non câblée, la broche n'a
                // pas de type : la section prend le verrou des variables partagées.
                ii.type = !ii.connected ? Type::Unknown
                          : ii.sourceType == Type::Semaphore ? Type::Semaphore
                          : ii.sourceType == Type::RwLock ? Type::RwLock
                          : Type::Mutex;
                if (ii.connected && isConcrete(ii.sourceType) && ii.sourceType != Type::Mutex && ii.sourceType != Type::Semaphore &&
                    ii.sourceType != Type::RwLock)
                    error(vi.name, n.id,
                          "Types incompatibles sur le verrou de la section exclusive : attendu un verrou, un verrou lecteurs-écrivain ou un "
                          "sémaphore, reçu " + typeLabel(ii.sourceType) + ".",
                          pin.id, ii.wire);
            } else if (pin.id == kPinTimeout && info.kind == NodeKind::Event) {
                // Le délai d'une structure d'événements (format 46) : facultatif, des millisecondes. Non câblé, elle attend
                // sans délai.
                ii.type = Type::I32;
                if (ii.connected && isConcrete(ii.sourceType)) {
                    if (!accepts(ii.sourceType, ii.type))
                        error(vi.name, n.id,
                              "Types incompatibles sur le délai de la structure d'événements : attendu " + typeLabel(ii.type) + ", des millisecondes, reçu " +
                                  typeLabel(ii.sourceType) + ".",
                              pin.id, ii.wire);
                    else ii.coerced = coercion(ii.sourceType, ii.type);
                }
            } else if (isCount || pin.id == kPinSelector) {
                const std::string name = isCount ? "le nombre d'itérations (N) de la boucle For" : "le sélecteur de la condition";
                ii.type = pin.type;
                if (!ii.connected) {
                    if (isCount && indexedInput) {
                        // N non câblé : la boucle s'arrête à la fin du plus court des tableaux indexés.
                    } else {
                        error(vi.name, n.id,
                              isCount ? "Le nombre d'itérations (N) de la boucle For n'est pas câblé." : "Le sélecteur de la condition n'est pas câblé.",
                              pin.id);
                    }
                } else if (isConcrete(ii.sourceType)) {
                    if (!isConcrete(ii.type)) {
                        // Le sélecteur d'une condition sur une énumération que le projet n'a pas (0.39) : déjà dit.
                    } else if (!accepts(ii.sourceType, ii.type)) {
                        // Le sélecteur dit la nature des cas : un booléen pour Vrai et Faux, sinon des valeurs.
                        const bool selectable = !isCount && (ii.sourceType == Type::Bool || isNumeric(ii.sourceType) || ii.sourceType == Type::String ||
                                                             ii.sourceType.base == Base::Enum);
                        error(vi.name, n.id,
                              "Types incompatibles sur " + name + " : attendu " + typeLabel(ii.type) + ", reçu " + typeLabel(ii.sourceType) + "." +
                                  (selectable ? " Les cas de cette condition sont faits pour un autre type de sélecteur : changez-le dans ses propriétés." : ""),
                              pin.id, ii.wire);
                    } else {
                        ii.coerced = coercion(ii.sourceType, ii.type);
                    }
                }
            } else {
                ii.type = ii.sourceType;   // un tunnel prend le type de ce qu'il reçoit ; un registre est affiné plus bas
            }
            info.in[pin.id] = ii;
        }

        // b. Face intérieure : ce que les cadres peuvent lire.
        std::vector<const Tunnel*> passes;
        for (const PinDef& pin : info.innerSources) {
            const Tunnel* t = n.findTunnel(pin.id);
            const bool builtin = t == nullptr;   // borne propre à la structure : i, N, temps écoulé, code d'une erreur…
            if (!builtin && t && t->kind == "pass") {
                // Passage : son type est celui de ce qu'un cadre y câble, connu une fois ce cadre analysé (c.).
                info.innerOut[pin.id] = Type::Unknown;
                passes.push_back(t);
                continue;
            }
            Type type = builtin ? pin.type : info.in[pin.id].sourceType;
            if (!builtin && isLoop && t && t->indexing && t->kind == "in" && isConcrete(type)) {
                if (type.isArray()) {
                    type = type.element();
                } else if (type == Type::Matrix) {
                    error(vi.name, n.id,
                          "Un tunnel d'entrée indexé de " + what + " reçoit une matrice : convertissez-la en tableau (« Matrice en tableau ») "
                          "pour en parcourir les lignes, ou désactivez l'indexation du tunnel.",
                          pin.id, info.in[pin.id].wire);
                    type = Type::Unknown;
                } else {
                    error(vi.name, n.id,
                          "Un tunnel d'entrée indexé de " + what + " doit recevoir un tableau (reçu " + typeLabel(type) +
                              "). Pour passer la valeur telle quelle, désactivez l'indexation du tunnel.",
                          pin.id, info.in[pin.id].wire);
                    type = Type::Unknown;
                }
            }
            info.innerOut[pin.id] = type;
        }
        // Un registre sur une variable a le type de la variable : il ne s'élargit pas avec ce qu'on lui
        // renvoie (une écriture qui ne s'accorde pas est signalée, voir typeVarRegister).
        std::vector<const Tunnel*> shifts;
        if (isLoop) {
            for (const Tunnel& t : n.tunnels) {
                if (t.kind != "shift") continue;
                if (t.var.empty()) {
                    shifts.push_back(&t);
                } else {
                    const auto v = va.vars.find(t.var);
                    info.innerOut[t.id] = v == va.vars.end() ? Type::Unknown : v->second.type;
                }
            }
        }

        // c. Cadres. Le type d'un registre à décalage est le type commun de sa valeur initiale et de la
        //    valeur qu'on lui renvoie à droite, laquelle dépend du contenu de la boucle : on analyse, on
        //    élargit, et on recommence tant qu'un type change. Un type ne peut que s'élargir (inconnu,
        //    puis entier, puis flottant) : le nombre de passes est borné.
        //    Le cadre écarté d'une désactivation est analysé comme les autres, pour que l'éditeur en
        //    montre les types ; ses erreurs ne bloquent rien.
        const std::size_t mark = result_.diagnostics.size();
        for (std::size_t pass = 0;; ++pass) {
            info.innerUsed.clear();
            info.innerReads.assign(n.frames.size(), {});
            std::set<std::string> given;   // passages auxquels un cadre déjà analysé a donné leur valeur
            for (const Tunnel* t : passes) info.innerOut[t->id] = Type::Unknown;
            for (std::size_t f = 0; f < n.frames.size(); ++f) {
                info.innerIn[f].clear();
                const bool dead = !info.frameLive[f];
                // Une structure de spécialisation (0.57) : un cadre ne se vérifie que pour les types qui le choisissent, dans
                // l'analyse de leur instance. Dans celle du VI lui-même, ou pour un cadre que T écarte, rien n'y est dit.
                const bool quiet = info.kind == NodeKind::Specialize && va.iface.generic && (dead || va.param.base == Base::Unknown);
                deadDepth_ += dead ? 1 : 0;
                quietDepth_ += quiet ? 1 : 0;
                // Une structure d'événements (format 46) : la valeur de l'événement a, dans chaque cadre, le type des
                // commandes que ce cadre écoute.
                if (info.kind == NodeKind::Event && f < info.eventValue.size()) {
                    info.innerOut[kPinEventValue] = info.eventValue[f];
                    info.innerOut[kPinEventBefore] = info.eventValue[f];
                }
                info.frameOrder[f] = analyzeDiagram(vi, va, n.frames[f], &info, f);
                deadDepth_ -= dead ? 1 : 0;
                quietDepth_ -= quiet ? 1 : 0;
                // Les cadres d'une séquence s'analysent dans l'ordre où ils s'exécutent : ce que celui-ci
                // câble sur un passage se lit, avec son type, dans les cadres qui le suivent.
                for (const Tunnel* t : passes) {
                    const InputInfo& value = info.innerIn[f][t->id];
                    if (value.connected && given.insert(t->id).second) info.innerOut[t->id] = value.sourceType;
                }
            }
            bool widened = false;
            for (const Tunnel* t : shifts) {
                const InputInfo& next = info.innerIn[0][t->id];
                Type& current = info.innerOut[t->id];
                if (!next.connected || !isConcrete(next.sourceType)) continue;
                const Type wider = isConcrete(current) ? unifyTypes(current, next.sourceType) : next.sourceType;
                if (wider != Type::Unknown && wider != current) {
                    current = wider;
                    widened = true;
                }
            }
            if (!widened || pass > 2 * shifts.size()) break;
            result_.diagnostics.erase(result_.diagnostics.begin() + static_cast<std::ptrdiff_t>(mark), result_.diagnostics.end());
        }

        // d. Contrôles propres à chaque broche, et types visibles de l'extérieur.
        if (info.kind == NodeKind::While) {
            InputInfo& stop = info.innerIn[0][kPinStop];
            stop.type = Type::Bool;
            const bool keepGoing = continuesWhileTrue(n);
            if (!stop.connected) {
                error(vi.name, n.id,
                      keepGoing ? "La condition de la boucle While n'est pas câblée : la boucle continue tant qu'elle est vraie."
                                : "La condition d'arrêt de la boucle While n'est pas câblée.",
                      kPinStop);
            } else if (isConcrete(stop.sourceType) && stop.sourceType != Type::Bool) {
                error(vi.name, n.id,
                      std::string(keepGoing ? "La condition de la boucle While" : "La condition d'arrêt de la boucle While") +
                          " doit être un booléen (reçu " + typeLabel(stop.sourceType) + ").",
                      kPinStop, stop.wire);
            }
        }
        if (info.kind == NodeKind::Timed) typeTimed(vi, info);
        if (info.kind == NodeKind::Try) typeTry(vi, info);
        if (info.kind == NodeKind::Event) typeEvents(vi, va, info);
        for (const Tunnel& t : n.tunnels) {
            if (t.kind == "in") {
                if (!info.in[t.id].connected && info.innerUsed.count(t.id))
                    error(vi.name, n.id, "Un tunnel d'entrée de " + what + " n'est pas câblé à l'extérieur.", t.id);
            } else if (t.kind == "out") {
                typeOutputTunnel(vi, info, t, what);
            } else if (t.kind == "pass") {
                if (info.kind == NodeKind::Sequence) typePassage(vi, info, t);
            } else if (isLoop && !t.var.empty()) {
                typeVarRegister(vi, va, info, t, what);
            } else if (isLoop) {
                typeShiftRegister(vi, info, t, what);
            }
            // Des tours qui s'exécutent en même temps (0.34) : aucun n'attend la valeur que rendrait le précédent.
            if (t.kind == "shift" && isParallel(n))
                error(vi.name, n.id,
                      "Une boucle For aux tours parallèles n'a pas de registre à décalage : un tour n'attend pas la fin du précédent. Sortez "
                      "une valeur par tour par un tunnel indexé (puis « Somme », « Maximum »…), comptez avec un compteur atomique, ou "
                      "décochez « tours en parallèle » dans les propriétés de la boucle.",
                      t.id);
        }
    }

    // --- La structure d'événements (format 46) ---

    // Les événements de chaque cadre. La commande d'un « valeur changée » existe, et l'utilisateur peut la régler : une
    // entrée du VI, une variable locale, une variable globale qui n'est pas une constante — à l'IHM du programme de la poser
    // en commande ; un événement n'a qu'un cadre. Ce que l'analyse retient va dans info.events, que le générateur lit ; le
    // type de la valeur, cadre par cadre, dans info.eventValue.
    void checkEvents(const Vi& vi, const ViAnalysis& va, NodeInfo& info)
    {
        const Node& n = *info.node;
        info.events.assign(n.frames.size(), {});
        info.eventValue.assign(n.frames.size(), Type::Unknown);
        info.timeoutFrame = -1;
        // Sa file d'événements est déclarée une fois, à côté de la fonction du VI (emitEvents, codegen.cpp).
        if (va.iface.generic)
            error(vi.name, n.id, "Une structure d'événements ne se pose pas dans un VI générique. Posez-la dans un VI ordinaire, qui appelle celui-ci.");
        else if (va.iface.form == "template")
            error(vi.name, n.id, "Une structure d'événements ne se pose pas dans un VI dont l'entrée ou la sortie répétable prend la forme d'un "
                                 "modèle variadique : sa fonction est écrite dans un en-tête, que chaque appelant inclut, et la file d'événements "
                                 "de la structure ne s'y déclare pas une seule fois. Choisissez la forme tableau, ou posez-la dans un autre VI.");
        std::map<std::string, std::size_t> taken;   // un événement, et le cadre qui le traite
        std::size_t total = 0;
        for (std::size_t f = 0; f < n.frames.size(); ++f) {
            bool typed = true;             // les commandes du cadre ont toutes le même type
            Type common = Type::Unknown;
            for (const Json& e : n.frames[f].values.items()) {
                EventWish w;
                w.kind = e["event"].asString();
                w.var = w.kind == kEventValue ? e["var"].asString() : std::string();
                w.last = w.kind == kEventValue && e["last"].asBool(false);
                std::string what = w.kind == kEventClosed ? "« fenêtre fermée »" : "« délai écoulé »";
                Type type = Type::Unknown;
                if (const IhmGesture* gesture = ihmGesture(w.kind)) {
                    if (!aimGesture(vi, va, n, e, *gesture, w)) continue;
                    what = std::string("« ") + gesture->said + " » de " + (w.said.empty() ? "la fenêtre" : "« " + w.said + " »");
                }
                if (w.kind == kEventValue) {
                    const auto found = va.vars.find(w.var);
                    if (found == va.vars.end()) {
                        error(vi.name, n.id, "Un cadre de la structure d'événements écoute une variable qui n'existe plus : retirez cet événement du cadre.");
                        continue;
                    }
                    const VarInfo& v = found->second;
                    what = "« valeur changée » de « " + v.name + " »";
                    if (v.scope == "out") {
                        error(vi.name, n.id, "« " + v.name + " » est une sortie du VI : sur une IHM c'est un indicateur, que l'utilisateur ne règle pas. "
                                             "Une structure d'événements écoute une commande : une entrée du VI, une variable locale ou une variable "
                                             "globale que l'IHM pose en commande.");
                        continue;
                    }
                    if (v.constant) {
                        error(vi.name, n.id, "« " + v.name + " » est une constante du projet : rien ne la règle, elle n'a pas d'événement « valeur changée ».");
                        continue;
                    }
                    if (isConcrete(v.type) && !(isValueBase(v.type.base) && !isGeneric(v.type))) {
                        error(vi.name, n.id, "« " + v.name + " » (" + typeLabel(v.type) + ") ne se montre pas sur une IHM : elle n'a pas de commande, donc pas "
                                             "d'événement « valeur changée ».");
                        continue;
                    }
                    type = v.type;
                }
                const auto first = taken.insert({w.kind + "\n" + w.var + "\n" + w.element + "\n" + w.decor, f});
                if (!first.second) {
                    // Deux fois dans le même cadre : la lecture du VI l'a déjà écarté ; ici, deux cadres.
                    error(vi.name, n.id, "L'événement " + what + " est traité par deux cadres de la structure d'événements : un seul peut le recevoir.");
                    continue;
                }
                if (w.kind == kEventTimeout) info.timeoutFrame = static_cast<int>(f);
                if (w.kind == kEventValue) {
                    if (common == Type::Unknown && typed) common = type;
                    typed = typed && isConcrete(type) && type == common;
                }
                info.events[f].push_back(w);
                ++total;
            }
            info.eventValue[f] = typed ? common : Type::Unknown;
            if (n.frames[f].values.size() == 0 && n.frames.size() > 1)
                report("warning", vi.name, n.id, "", "",
                       "Le cadre " + std::to_string(f + 1) + " de la structure d'événements ne traite aucun événement : il ne s'exécutera jamais. "
                       "Donnez-lui ses événements dans les propriétés de la structure, ou supprimez-le.");
        }
        if (total == 0)
            error(vi.name, n.id, "La structure d'événements ne traite aucun événement : elle attendrait sans fin. Donnez à un cadre au moins un "
                                 "événement, dans les propriétés de la structure.");
    }

    // L'élément dont un cadre attend un geste (format 51) : w.var, w.element ou w.decor, et w.said, comme on le dit ; rien :
    // la fenêtre. Faux, et l'erreur est dite, s'il n'existe plus. Qu'une IHM le montre, qu'il prenne le clavier :
    // checkIhmGestures (view.cpp) le dit, une fois tous les VI analysés.
    bool aimGesture(const Vi& vi, const ViAnalysis& va, const Node& n, const Json& e, const IhmGesture& gesture, EventWish& w)
    {
        const std::string awaits = std::string("Un cadre de la structure d'événements attend « ") + gesture.said + " »";
        const std::string cure = " : retirez cet événement du cadre.";
        w.var = e[kIhmPropVar].asString();
        w.element = e[kIhmPropElement].asString();
        w.decor = e[kIhmPropDecor].asString();
        if (!w.var.empty()) {
            // Une variable du VI, ou une globale du projet, dont ce VI ne lit peut-être pas la valeur.
            const auto v = va.vars.find(w.var);
            const auto g = result_.globals.find(w.var);
            if (v == va.vars.end() && g == result_.globals.end()) {
                error(vi.name, n.id, awaits + " d'une variable qui n'existe plus" + cure);
                return false;
            }
            w.said = v != va.vars.end() ? v->second.name : g->second.name;
        } else if (!w.element.empty()) {
            w.said = w.element;
            // Le projet a une vue dessinée : elle a cet élément, ou la structure est en erreur.
            if (project_.hasView() && !project_.isLibrary() && project_.view.drawn() &&
                std::none_of(project_.view.items.begin(), project_.view.items.end(), [&](const ViewItem& item) { return item.id == w.element; })) {
                error(vi.name, n.id, awaits + " de « " + w.element + " », un élément que la vue web « " + project_.view.name + " » n'a pas, ou n'a plus : retirez "
                                         "cet événement du cadre, ou redonnez cet ID à l'élément, dans l'éditeur de la vue.");
                return false;
            }
        } else if (!w.decor.empty()) {
            if (std::none_of(vi.panel.begin(), vi.panel.end(), [&](const PanelItem& item) { return item.id == w.decor; })) {
                error(vi.name, n.id, awaits + " d'un décor qui n'est pas, ou n'est plus, sur la face-avant de ce VI" + cure);
                return false;
            }
            w.said = faceDecorSaid(vi, w.decor);
        }
        return true;
    }

    // Ce qu'un cadre lit de son événement, une fois les cadres analysés : la valeur et celle d'avant ne se lisent que là
    // où elles ont un type, et ce que dit un geste que là où il y en a un. Et le délai : un cadre « délai écoulé » ne
    // s'exécute que s'il est câblé.
    void typeEvents(const Vi& vi, const ViAnalysis& va, NodeInfo& info)
    {
        const Node& n = *info.node;
        for (std::size_t f = 0; f < info.events.size() && f < info.innerReads.size(); ++f) {
            static const std::pair<const char*, std::pair<const char*, const char*>> kSaid[] = {
                {kPinEventWhat, {"« événement »", "n'attend aucun geste."}},
                {kPinEventX, {"L'endroit du clic", "n'en attend aucun."}},
                {kPinEventY, {"L'endroit du clic", "n'en attend aucun."}},
                {kPinEventKey, {"La touche", "n'en attend aucune."}},
                {kPinEventRow, {"La ligne d'une case", "n'attend ni case changée, ni case choisie."}},
                {kPinEventCol, {"La colonne d'une case", "n'attend ni case changée, ni case choisie."}},
                {kPinEventName, {"Le nom d'une colonne ou d'une branche", "n'attend ni case, ni branche."}},
            };
            for (const auto& [pin, said] : kSaid) {
                if (!info.innerReads[f].count(pin) || eventGives(info.events[f], pin)) continue;
                error(vi.name, n.id, said.first + (" ne se lit pas dans le cadre " + std::to_string(f + 1)) + " de la structure d'événements : ce cadre " + said.second, pin);
            }
        }
        for (std::size_t f = 0; f < n.frames.size() && f < info.innerReads.size(); ++f) {
            if (isConcrete(info.eventValue[f])) continue;
            for (const char* pin : {kPinEventValue, kPinEventBefore}) {
                if (!info.innerReads[f].count(pin)) continue;
                std::vector<std::string> names;
                for (const EventWish& w : info.events[f]) {
                    const auto v = va.vars.find(w.var);
                    if (w.kind == kEventValue && v != va.vars.end()) names.push_back("« " + v->second.name + " » (" + typeLabel(v->second.type) + ")");
                }
                const std::string which = pin == std::string(kPinEventValue) ? "La valeur de l'événement" : "La valeur d'avant l'événement";
                error(vi.name, n.id,
                      names.empty() ? which + " ne se lit pas dans le cadre " + std::to_string(f + 1) +
                                          " de la structure d'événements : ce cadre ne traite aucun « valeur changée »."
                      : names.size() == 1 ? which + " ne se lit pas dans le cadre " + std::to_string(f + 1) + " de la structure d'événements : le type de " +
                                                names[0] + " n'est pas connu. Précisez-le dans les propriétés de la variable."
                                          : which + " ne se lit pas dans le cadre " + std::to_string(f + 1) +
                                                " de la structure d'événements : ses commandes n'ont pas toutes le même type (" + join(names, ", ") +
                                                "). Donnez un cadre à chaque type, ou lisez les commandes elles-mêmes.",
                      pin);
                break;
            }
        }
        const auto timeout = info.in.find(kPinTimeout);
        if (info.timeoutFrame >= 0 && (timeout == info.in.end() || !timeout->second.connected))
            report("warning", vi.name, n.id, kPinTimeout, "",
                   "Un cadre de la structure d'événements traite « délai écoulé », mais son délai n'est pas câblé : sans délai, ce cadre ne "
                   "s'exécute pas. Câblez des millisecondes sur le bord gauche de la structure.");
    }

    // Boucle cadencée : ce qu'elle relit à la fin de chaque tour. Seule la période est obligatoire ;
    // sans nombre de tours ni condition d'arrêt, la boucle tourne sans fin.
    void typeTimed(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        const auto sink = [&](const char* pin, Type type, const std::string& name) {
            InputInfo& ii = info.innerIn[0][pin];
            ii.type = type;
            if (!ii.connected || !isConcrete(ii.sourceType)) return;
            if (!accepts(ii.sourceType, type))
                error(vi.name, n.id,
                      "Types incompatibles sur " + name + " de la boucle cadencée : attendu " + typeLabel(type) + ", reçu " +
                          typeLabel(ii.sourceType) + ".",
                      pin, ii.wire);
            else ii.coerced = coercion(ii.sourceType, type);
        };
        sink(kPinPeriod, Type::F64, "la période");
        sink(kPinTurns, Type::I32, "le nombre de tours (N)");
        sink(kPinReset, Type::Bool, "la remise à zéro");
        sink(kPinStop, Type::Bool, "la condition d'arrêt");
        if (!info.innerIn[0][kPinPeriod].connected)
            error(vi.name, n.id, "La période de la boucle cadencée n'est pas câblée : reliez-y une durée en millisecondes.", kPinPeriod);
    }

    // Gestion d'erreur : le code et le message de l'erreur, comme la borne « relancer », n'existent
    // que dans le cadre « En cas d'erreur ».
    void typeTry(const Vi& vi, NodeInfo& info)
    {
        const Node& n = *info.node;
        for (std::size_t f = 0; f < info.innerIn.size(); ++f) {
            InputInfo& again = info.innerIn[f][kPinRethrow];
            again.type = Type::Bool;
            if (f == kTryCatch) {
                if (again.connected && isConcrete(again.sourceType) && again.sourceType != Type::Bool)
                    error(vi.name, n.id,
                          "La borne « relancer » de la gestion d'erreur doit recevoir un booléen (reçu " + typeLabel(again.sourceType) + ").",
                          kPinRethrow, again.wire);
                continue;
            }
            if (again.connected)
                error(vi.name, n.id, "La borne « relancer » de la gestion d'erreur ne se câble que dans le cadre « En cas d'erreur ».",
                      kPinRethrow, again.wire);
            for (const char* pin : {kPinErrorCode, kPinErrorMessage}) {
                if (f >= info.innerReads.size() || !info.innerReads[f].count(pin)) continue;
                error(vi.name, n.id, "Le code et le message d'une erreur ne se lisent que dans le cadre « En cas d'erreur » de la gestion d'erreur.", pin);
                break;
            }
        }
        if (n.frames.size() <= kTryFinally) return;
        if (!hasContent(n.frames[kTryBody]))
            report("warning", vi.name, n.id, "", "", "Le cadre « Essayer » de cette gestion d'erreur est vide : aucune erreur ne peut y être levée.");
        else if (!info.catches && !hasContent(n.frames[kTryFinally]))
            report("warning", vi.name, n.id, "", "",
                   "Cette gestion d'erreur n'attrape rien : ses cadres « En cas d'erreur » et « Dans tous les cas » sont vides.");
    }

    // Passage d'une séquence : la valeur qu'un cadre y câble, lue dans les cadres qui le suivent. Un
    // seul cadre la donne, et aucun cadre ne la lit avant qu'elle existe.
    void typePassage(const Vi& vi, NodeInfo& info, const Tunnel& t)
    {
        const Node& n = *info.node;
        std::size_t writers = 0;
        std::size_t writer = 0;
        const Type type = info.innerOut[t.id];   // celui de ce que lui câble le premier cadre qui le fait
        for (std::size_t f = 0; f < info.innerIn.size(); ++f) {
            InputInfo& value = info.innerIn[f][t.id];
            value.type = type;   // le passage prend le type de ce qu'il reçoit, sans conversion
            if (value.connected && writers++ == 0) writer = f;
        }
        if (writers > 1)
            error(vi.name, n.id, "Un passage de la séquence est câblé dans plusieurs cadres : un seul lui donne sa valeur.", t.id);
        for (std::size_t f = 0; f < info.innerReads.size(); ++f) {
            if (!info.innerReads[f].count(t.id)) continue;
            if (writers == 0) {
                error(vi.name, n.id, "Un passage de la séquence est lu sans qu'aucun cadre lui donne sa valeur.", t.id);
            } else if (f < writer) {
                error(vi.name, n.id,
                      "Un passage de la séquence est lu dans le cadre " + std::to_string(f + 1) + ", avant le cadre " + std::to_string(writer + 1) +
                          " qui lui donne sa valeur : un fil ne remonte pas vers un cadre précédent.",
                      t.id);
            } else if (f == writer) {
                error(vi.name, n.id,
                      "Un passage de la séquence est lu dans le cadre " + std::to_string(f + 1) +
                          ", celui-là même qui lui donne sa valeur : il ne se lit que dans les cadres suivants.",
                      t.id);
            } else {
                continue;
            }
            break;   // une erreur par passage suffit
        }
    }

    // Tunnel de sortie : dernière valeur produite par une boucle, valeur du cas exécuté d'une
    // condition, valeur donnée par l'un des cadres d'une séquence, ou par le cadre retenu d'une
    // désactivation.
    void typeOutputTunnel(const Vi& vi, NodeInfo& info, const Tunnel& t, const std::string& what)
    {
        const Node& n = *info.node;
        if (info.kind == NodeKind::Try && info.innerIn.size() > kTryFinally) {
            typeTryOutput(vi, info, t);
            return;
        }
        const bool isLoop = fl::isLoop(info.kind);
        std::size_t wired = 0;       // cadres générés où le tunnel est câblé
        std::size_t live = 0;        // cadres générés
        Type common = Type::Unknown;
        Type first = Type::Unknown;
        Type clash = Type::Unknown;
        bool conflict = false;
        for (std::size_t f = 0; f < info.innerIn.size(); ++f) {
            if (!info.frameLive[f]) continue;
            ++live;
            const InputInfo& ii = info.innerIn[f][t.id];
            if (!ii.connected) continue;
            ++wired;
            if (!isConcrete(ii.sourceType)) continue;
            if (common == Type::Unknown) {
                common = ii.sourceType;
                first = ii.sourceType;
            } else {
                const Type u = unifyTypes(common, ii.sourceType);
                if (u == Type::Unknown) {
                    conflict = true;
                    clash = ii.sourceType;
                } else {
                    common = u;
                }
            }
        }
        const bool used = info.usedOut.count(t.id) > 0;
        if (t.indexing && isLoop) {
            // Tunnel indexé : un tableau de la valeur de chaque itération.
            InputInfo& ii = info.innerIn[0][t.id];
            ii.type = ii.sourceType;
            Type result = Type::Unknown;
            if (!ii.connected) {
                if (used) error(vi.name, n.id, "Un tunnel de sortie de " + what + " n'est pas câblé à l'intérieur.", t.id);
            } else if (ii.sourceType == Type::Matrix) {
                error(vi.name, n.id,
                      "Une matrice ne forme pas de tableau : désactivez l'indexation de ce tunnel de sortie de " + what +
                          ", ou convertissez la matrice en tableau (« Matrice en tableau »).",
                      t.id, ii.wire);
            } else if (ii.sourceType == Type::Instrument || isReference(ii.sourceType) || ii.sourceType == Type::Image ||
                       ii.sourceType == Type::Sound || isDict(ii.sourceType)) {
                const std::string kind = ii.sourceType == Type::Instrument ? "Une session d'instrument"
                                         : ii.sourceType == Type::Image    ? std::string("Une image")
                                         : ii.sourceType == Type::Sound    ? std::string("Un son")
                                         : isDict(ii.sourceType)           ? std::string("Un dictionnaire")
                                                                           : referenceName(ii.sourceType.base, true);
                error(vi.name, n.id, kind + " ne forme pas de tableau : désactivez l'indexation de ce tunnel de sortie de " + what + ".", t.id,
                      ii.wire);
            } else if (isConcrete(ii.sourceType)) {
                if (ii.sourceType.rank >= kMaxRank)
                    error(vi.name, n.id, "Un tunnel de sortie indexé de " + what + " produirait un tableau à trop de dimensions.", t.id, ii.wire);
                else result = ii.sourceType.arrayOf();
            }
            info.out[t.id] = result;
            return;
        }
        if (info.kind == NodeKind::Case) {
            const bool boolean = info.caseKind == CaseKind::Bool && n.frames.size() == 2;
            if (wired < live && (wired > 0 || used))
                error(vi.name, n.id,
                      boolean ? "Un tunnel de sortie de la condition doit être câblé dans les deux cas, Vrai et Faux."
                              : "Un tunnel de sortie de la condition doit être câblé dans tous ses cas.",
                      t.id);
            if (conflict)
                error(vi.name, n.id,
                      boolean ? std::string("Types incompatibles sur un tunnel de sortie de la condition : ") +
                                    typeLabel(info.innerIn[0][t.id].sourceType) + " dans le cas Vrai, " +
                                    typeLabel(info.innerIn[1][t.id].sourceType) + " dans le cas Faux."
                              : std::string("Types incompatibles sur un tunnel de sortie de la condition : ses cas y câblent ") +
                                    typeLabel(first) + " et " + typeLabel(clash) + ".",
                      t.id);
        } else if (info.kind == NodeKind::Sequence) {
            // Les cadres s'exécutent tous : un seul peut donner sa valeur au tunnel.
            if (wired > 1) error(vi.name, n.id, "Un tunnel de sortie de la séquence est câblé dans plusieurs cadres : un seul lui donne sa valeur.", t.id);
            else if (wired == 0 && used) error(vi.name, n.id, "Un tunnel de sortie de " + what + " n'est pas câblé à l'intérieur.", t.id);
        } else if (info.kind == NodeKind::Specialize) {
            // Une instance (0.57) : le cadre que T choisit doit le câbler. Le VI lui-même, T inconnu : chaque instance le dira.
            const ViAnalysis& own = result_.vis[vi.name];
            if (own.iface.generic && own.param.base == Base::Unknown) {
                if (conflict) common = Type::Unknown;   // des cadres de types différents : chaque instance aura le sien
                conflict = false;
            } else if (info.chosen >= 0 && wired == 0 && used)
                error(vi.name, n.id,
                      "Un tunnel de sortie de la structure de spécialisation n'est pas câblé dans le cadre « " +
                          specializeFrameLabel(n.frames[static_cast<std::size_t>(info.chosen)]) + " », celui que T = " + typeLabel(own.param) +
                          " choisit.",
                      t.id);
        } else if (info.kind == NodeKind::Event) {
            // Comme dans LabVIEW : un cadre qui ne câble pas un tunnel de sortie lui laisse la valeur d'office de son type
            // (faux, zéro, un texte vide). Il faut qu'un cadre au moins le câble : c'est lui qui lui donne son type.
            if (wired == 0 && used) error(vi.name, n.id, "Un tunnel de sortie de la structure d'événements n'est câblé dans aucun de ses cadres.", t.id);
            if (conflict)
                error(vi.name, n.id,
                      std::string("Types incompatibles sur un tunnel de sortie de la structure d'événements : ses cadres y câblent ") + typeLabel(first) +
                          " et " + typeLabel(clash) + ".",
                      t.id);
        } else if (info.kind == NodeKind::Disable) {
            // Selon l'état, c'est l'un ou l'autre cadre qui s'exécute : chacun de ceux qui peuvent l'être doit le câbler.
            if (wired < live && (wired > 0 || used))
                error(vi.name, n.id,
                      live > 1 ? "Un tunnel de sortie de la structure de désactivation doit être câblé dans ses deux cadres, Actif et Inactif."
                               : std::string("Un tunnel de sortie de la structure de désactivation n'est pas câblé dans le cadre ") +
                                     (info.frameLive[0] ? "Actif" : "Inactif") + ", celui qui s'exécute.",
                      t.id);
            if (conflict)
                error(vi.name, n.id,
                      std::string("Types incompatibles sur un tunnel de sortie de la structure de désactivation : ") + typeLabel(first) +
                          " dans le cadre Actif, " + typeLabel(clash) + " dans le cadre Inactif.",
                      t.id);
        } else if (wired == 0 && used) {
            error(vi.name, n.id, "Un tunnel de sortie de " + what + " n'est pas câblé à l'intérieur.", t.id);
        }
        if (conflict) common = Type::Unknown;
        for (auto& sinks : info.innerIn) {
            InputInfo& ii = sinks[t.id];
            ii.type = common;
            ii.coerced = ii.connected && isConcrete(ii.sourceType) && isConcrete(common) && coercion(ii.sourceType, common);
        }
        info.out[t.id] = common;
    }

    // Tunnel de sortie d'une gestion d'erreur : « Essayer » lui donne sa valeur quand tout se passe
    // bien, « En cas d'erreur » quand ce cadre attrape une erreur. « Dans tous les cas » ne lui en
    // donne jamais : il s'exécute après l'un comme après l'autre.
    void typeTryOutput(const Vi& vi, NodeInfo& info, const Tunnel& t)
    {
        const Node& n = *info.node;
        const InputInfo& body = info.innerIn[kTryBody][t.id];
        const InputInfo& handler = info.innerIn[kTryCatch][t.id];
        const InputInfo& last = info.innerIn[kTryFinally][t.id];
        const bool used = info.usedOut.count(t.id) > 0;
        if (last.connected)
            error(vi.name, n.id,
                  "Un tunnel de sortie de la gestion d'erreur ne se câble pas dans le cadre « Dans tous les cas » : c'est « Essayer » "
                  "qui lui donne sa valeur, ou « En cas d'erreur » quand une erreur est attrapée.",
                  t.id, last.wire);
        if (!body.connected) {
            if (used || handler.connected)
                error(vi.name, n.id, "Un tunnel de sortie de la gestion d'erreur doit être câblé dans le cadre « Essayer ».", t.id);
        } else if (info.catches && !handler.connected) {
            error(vi.name, n.id,
                  "Un tunnel de sortie de la gestion d'erreur doit être câblé aussi dans le cadre « En cas d'erreur » : c'est la valeur "
                  "qu'il donne quand une erreur est attrapée.",
                  t.id);
        }
        Type common = Type::Unknown;
        bool conflict = false;
        for (const InputInfo* ii : {&body, &handler}) {
            if (!ii->connected || !isConcrete(ii->sourceType)) continue;
            const Type u = common == Type::Unknown ? ii->sourceType : unifyTypes(common, ii->sourceType);
            if (u == Type::Unknown) conflict = true;
            else common = u;
        }
        if (conflict) {
            error(vi.name, n.id,
                  "Types incompatibles sur un tunnel de sortie de la gestion d'erreur : " + typeLabel(body.sourceType) +
                      " dans le cadre « Essayer », " + typeLabel(handler.sourceType) + " dans le cadre « En cas d'erreur ».",
                  t.id);
            common = Type::Unknown;
        }
        for (auto& sinks : info.innerIn) {
            InputInfo& ii = sinks[t.id];
            ii.type = common;
            ii.coerced = ii.connected && isConcrete(ii.sourceType) && isConcrete(common) && coercion(ii.sourceType, common);
        }
        info.out[t.id] = common;
    }

    void typeShiftRegister(const Vi& vi, NodeInfo& info, const Tunnel& t, const std::string& what)
    {
        const Node& n = *info.node;
        const Type type = info.innerOut[t.id];
        InputInfo& next = info.innerIn[0][t.id];   // valeur renvoyée, à droite et à l'intérieur
        InputInfo& init = info.in[t.id];           // valeur initiale, à gauche et à l'extérieur
        next.type = type;
        init.type = type;
        if (!next.connected) {
            error(vi.name, n.id,
                  "Un registre à décalage de " + what + " n'est pas câblé à droite : reliez-y la valeur à reporter à l'itération suivante.",
                  t.id);
        } else if (!isConcrete(type)) {
            error(vi.name, n.id, "Le type d'un registre à décalage de " + what + " est indéterminé : câblez sa valeur initiale, à gauche.",
                  t.id);
        } else if (isConcrete(next.sourceType)) {
            if (!accepts(next.sourceType, type))
                error(vi.name, n.id,
                      "Types incompatibles sur un registre à décalage de " + what + " : valeur initiale " + typeLabel(type) +
                          ", valeur renvoyée " + typeLabel(next.sourceType) + ".",
                      t.id, next.wire);
            else next.coerced = coercion(next.sourceType, type);
        }
        if (init.connected && isConcrete(init.sourceType) && isConcrete(type)) init.coerced = coercion(init.sourceType, type);
        info.out[t.id] = type;
    }

    // Registre qui travaille sur une variable (0.20) : il en a le type, et ce qu'on lui câble à droite
    // s'y écrit à la fin de chaque tour, avec les mêmes règles qu'une écriture. Il part de la valeur
    // de la variable : rien ne se câble à sa gauche, dehors.
    void typeVarRegister(const Vi& vi, ViAnalysis& va, NodeInfo& info, const Tunnel& t, const std::string& what)
    {
        const Node& n = *info.node;
        InputInfo& next = info.innerIn[0][t.id];   // valeur à écrire, à droite et à l'intérieur
        InputInfo& init = info.in[t.id];           // sans objet : signalé s'il est câblé
        const auto it = va.vars.find(t.var);
        if (it == va.vars.end()) {
            error(vi.name, n.id,
                  "Un registre à décalage de " + what +
                      " travaille sur une variable qui n'existe plus : choisissez-en une autre, ou faites-le travailler sur une copie.",
                  t.id);
            info.out[t.id] = Type::Unknown;
            return;
        }
        VarInfo& v = it->second;
        const Type type = v.type;
        next.type = type;
        init.type = type;
        info.out[t.id] = type;
        if (refuseListAccess(vi, n, t.var, t.id)) return;
        if (init.connected)
            error(vi.name, n.id,
                  "Le registre sur la variable « " + v.name + " » part de la valeur de la variable : il ne prend pas de valeur initiale à gauche.",
                  t.id, init.wire);
        if (v.constant) {
            error(vi.name, n.id,
                  "« " + v.name + " » est une constante du projet : un registre ne peut pas travailler dessus, puisqu'il y écrit à chaque tour. "
                  "Faites-le travailler sur une copie.",
                  t.id);
            return;
        }
        if (!next.connected) {
            error(vi.name, n.id,
                  "Le registre sur la variable « " + v.name +
                      " » n'est pas câblé à droite : reliez-y la valeur à écrire dans la variable à la fin de chaque tour.",
                  t.id);
            return;
        }
        if (next.source.node == n.id && next.source.pin == t.id) return;   // relié à lui-même : la variable ne change pas
        if (!isConcrete(next.sourceType)) return;
        bool clash = false;
        if (v.automatic && deadDepth_ == 0) {
            // Comme pour une écriture : le type d'une variable automatique se déduit de tout ce qu'on y écrit.
            Type& seen = inferred_[t.var];
            const Type common = seen == Type::Unknown ? next.sourceType : unifyTypes(seen, next.sourceType);
            if (common == Type::Unknown) {
                clash = true;
                error(vi.name, n.id,
                      "Types incompatibles sur la variable « " + v.name + " » : elle reçoit ailleurs " + typeLabel(seen) + ", ici " +
                          typeLabel(next.sourceType) + ".",
                      t.id, next.wire);
            } else {
                seen = common;
            }
        }
        if (!clash && isConcrete(type)) {
            if (!accepts(next.sourceType, type))
                error(vi.name, n.id,
                      "Types incompatibles sur le registre de la variable « " + v.name + " » : la variable est " + typeLabel(type) +
                          ", la valeur renvoyée " + typeLabel(next.sourceType) + ".",
                      t.id, next.wire);
            else next.coerced = coercion(next.sourceType, type);
        }
    }

    const Project& project_;
    ProjectAnalysis& result_;
    std::map<std::string, int> state_;   // 0 : à faire, 1 : en cours, 2 : fait
    std::set<std::pair<std::string, std::string>> recursiveCalls_;
    std::set<std::string> viNodeIds_;    // tous les nœuds du VI en cours d'analyse
    std::map<std::string, std::set<std::string>> conditionalNodes_;   // par VI : accès placés dans une boucle For ou une condition
    const std::set<std::string>* conditional_ = nullptr;              // ceux du VI en cours d'analyse
    std::map<std::string, Type> inferred_;   // passe en cours : type commun de ce qu'on écrit dans chaque variable automatique
    int deadDepth_ = 0;                      // > 0 : on analyse le cadre écarté d'une structure de désactivation
    int quietDepth_ = 0;                     // > 0 : un cadre d'une structure de spécialisation que l'analyse ne vérifie pas (0.57)
    std::map<std::string, Expected> expected_;            // « VI\nvariable » : ce qu'attendent les entrées que nourrit celle-ci
    std::set<std::string> expecting_;                     // celles dont le parcours est en cours
    // Ce que définissent les macros (0.28), sans puis avec FL_DEBUG : au bout de la liste du projet, et au
    // bout de celle de chaque VI, lue à sa suite.
    std::pair<MacroSet, MacroSet> projectWorlds_;
    std::map<std::string, std::pair<MacroSet, MacroSet>> viWorlds_;
    // Tâches (0.29) : par VI, ses accès aux variables avec la tâche qui contient chacun, les VI appelés
    // depuis une tâche, et les nœuds d'arguments posés dans une tâche.
    std::string currentVi_;
    std::map<std::string, std::vector<Access>> taskAccesses_;
    std::map<std::string, std::set<std::string>> taskCallees_;
    std::map<std::string, std::vector<std::string>> argsInTasks_;
    // Classes (0.41) : par membre, le nom C++ de sa classe et de sa fonction membre ; par classe, les noms C++ que
    // ses membres ne donnent pas à une variable.
    std::map<std::string, std::pair<std::string, std::string>> memberIdents_;
    std::map<std::string, std::set<std::string>> classIdents_;
    // Les opérateurs (0.46) : ceux dont la forme a une erreur, que nul bloc n'applique ; chaque bloc qui en applique un ; par
    // VI, les blocs posés dans une tâche qui peuvent en appliquer un.
    std::set<std::string> badOperators_;
    struct OperatorCall {
        std::string vi, node, key;
    };
    std::vector<OperatorCall> operatorCalls_;
    std::map<std::string, std::set<std::string>> operatorTaskNodes_;
    // Les VI génériques (0.55) : les noms par lesquels un nœud de code appelle un VI (celui de sa fonction C++), avec les VI qui
    // le portent ; par VI générique, son état avant toute analyse, et les diagnostics de son analyse, T inconnu ; ceux dont une
    // instance est en cours d'analyse ; les instances qu'appelle du code hors de toute instance, et celles qu'appelle chaque
    // instance, « VI\nclé ».
    std::map<std::string, std::vector<std::string>> codeNames_;
    std::map<std::string, ViAnalysis> genericBase_;
    std::map<std::string, std::vector<Diagnostic>> ownDiagnostics_;
    std::set<std::string> instancing_;
    std::set<std::string> instanceRoots_;
    std::map<std::string, std::set<std::string>> instanceEdges_;
};

}  // namespace

// Les VI qu'une bibliothèque exporte : il en faut un, et chacun doit avoir un équivalent en C (library.h).
static void checkExports(const Project& project, ProjectAnalysis& result)
{
    if (!project.isLibrary()) return;
    const auto error = [&](const std::string& message) {
        Diagnostic d;
        d.severity = "error";
        d.message = message;
        result.diagnostics.push_back(d);
    };
    for (const auto& kv : project.vis)
        if (!kv.second.isMember()) result.exportable[kv.first] = {exportName(project, result, kv.first), exportRefusal(project, result, kv.first)};
    if (project.exports.empty())
        error("Le projet produit une bibliothèque, et n'exporte aucun VI : cochez « Exporter ce VI » dans les propriétés de ceux que d'autres programmes appelleront.");
    for (const std::string& vi : project.exports) {
        const std::string why = exportRefusal(project, result, vi);
        if (!why.empty()) error(why);
    }
}

// Les variables globales posées sur une face-avant (faceGlobals, codegen.h) : ce que la face-avant en ignore, et la
// commande que le diagramme écrit aussi. Des avertissements du VI : rien de cela n'empêche de construire.
static void checkFaceGlobals(const Project& project, ProjectAnalysis& result)
{
    for (const auto& kv : project.vis) {
        if (!kv.second.hasPanelGlobals()) continue;
        // Chaque globale posée, montrée ou non : son élément est dans le VI, et c'est là qu'on le retire.
        for (const PanelItem& item : kv.second.panel)
            if (!item.global.empty() && result.globals.count(item.global) && !kv.second.findVariable(item.global)) result.faces[item.global].push_back(kv.first);
        for (const std::string& message : faceGlobals(project, result, kv.first).warnings) {
            Diagnostic d;
            d.severity = "warning";
            d.vi = kv.first;
            d.message = message;
            result.diagnostics.push_back(d);
        }
    }
}

ProjectAnalysis analyzeProject(const Project& project)
{
    ProjectAnalysis result;
    if (project.text) {   // sans diagramme, rien à analyser : le compilateur lira ses sources
        checkTextProject(project, result);
        return result;
    }
    Analyzer analyzer(project, result);
    analyzer.run();
    checkExports(project, result);
    checkFaceGlobals(project, result);
    checkView(project, result);   // la vue web du projet, s'il en choisit une (view.h)
    return result;
}

}  // namespace fl
