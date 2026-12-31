// banc_disque_windows.cpp — la branche Windows de disk_transport.cpp (les fichiers d'une IHM, après la 0.62), exécutée sous Linux
// contre un faux Windows : deux lecteurs, un partage du réseau, un dossier interdit, un lecteur vide, un chemin de plus de 260
// caractères ; et la boîte « Ouvrir » ou « Enregistrer sous », par COM.
//
// Les doublures reproduisent le comportement documenté de Windows. GetFullPathNameW part du dossier courant, suit « . » et « .. »,
// change « / » en « \ », garde le séparateur de la fin, et rend la taille qu'il faut, zéro compris, quand le tampon est trop petit.
// FindFirstFileExW rend d'abord « . » et « .. », sauf à la racine d'un lecteur — où, s'il est vide, il ne trouve rien ; au-delà de
// 260 caractères, un chemin ne se lit qu'avec « \\?\ », et ne suit alors ni « / » ni « .. ». CoCreateInstance veut un fil où COM est
// ouvert ; un objet se rend par Release, un texte par CoTaskMemFree ; SetFileTypes ne se donne qu'une fois.
//
// Le banc lit ses demandes et y répond comme tests/banc_disque.cpp, une ligne par demande, les champs séparés par des tabulations :
//   liste <chemin> | ici | places
//   boite <sorte> <titre> <fichiers> <valeur> <fenêtre> <ce qu'on y fait>
// « ce qu'on y fait » : « choisi <chemin> », « ferme », « panne » (la boîte ne se montre pas), « rien » (elle ne rend aucun élément),
// « sans nom » (un élément qui n'est pas un fichier). La réponse dit ce qu'on a demandé à la boîte, dans l'ordre.
// Options : --sans-shell, --sans-classe, --com-refuse, --windows-7 (sans SetThreadDpiAwarenessContext).
// Chaque réponse est suivie d'une ligne « fautes », vide si tout a été rendu et bien demandé.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#define _WIN32 1
#include "disk_transport.cpp"
#undef _WIN32

namespace faux {

using fl::disk::FileDialog;
using fl::disk::FilterSpec;
using fl::disk::Guid;
using fl::disk::Hr;
using fl::disk::ShellItem;
using fl::disk::Unknown;

std::vector<std::string> g_fautes;
void faute(const std::string& quoi) { g_fautes.push_back(quoi); }

// UTF-8 et les wchar_t de Linux, sans passer par ce qu'on essaie.
std::wstring large(const std::string& s)
{
    std::wstring out;
    for (std::size_t i = 0; i < s.size();) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        const int n = c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4;
        unsigned long cp = n == 1 ? c : c & (0xFFu >> (n + 1));
        for (int k = 1; k < n && i + static_cast<std::size_t>(k) < s.size(); ++k) cp = (cp << 6) | (static_cast<unsigned char>(s[i + static_cast<std::size_t>(k)]) & 0x3Fu);
        out.push_back(static_cast<wchar_t>(cp));
        i += static_cast<std::size_t>(n);
    }
    return out;
}
std::string etroit(const std::wstring& w)
{
    std::string out;
    for (const wchar_t ch : w) {
        const unsigned long cp = static_cast<unsigned long>(ch);
        if (cp < 0x80) out += static_cast<char>(cp);
        else if (cp < 0x800) {
            out += static_cast<char>(0xC0 | (cp >> 6));
            out += static_cast<char>(0x80 | (cp & 0x3F));
        } else {
            out += static_cast<char>(0xE0 | (cp >> 12));
            out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
            out += static_cast<char>(0x80 | (cp & 0x3F));
        }
    }
    return out;
}
std::string json(const std::string& s)
{
    std::string out = "\"";
    for (const char c : s) {
        if (c == '"' || c == '\\') out += '\\';
        out += c;
    }
    return out + "\"";
}

// --- Le disque -----------------------------------------------------------------------------------------------------------------

struct Fichier {
    std::string nom;
    DWORD attributs;
    std::uint64_t taille;
    std::uint64_t date;   // un FILETIME
};
const DWORD kDossier = FILE_ATTRIBUTE_DIRECTORY;
const std::uint64_t kDate = (1798466700ull + 11644473600ull) * 10000000ull;   // le 28 décembre 2026, 14:05:00
const std::string kLong(200, 'l');

std::map<std::string, std::vector<Fichier>> g_dossiers = {
    {"C:\\", {{"$RECYCLE.BIN", kDossier | FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM, 0, kDate}, {"interdit", kDossier, 0, kDate}, {"mesures", kDossier, 0, kDate}, {"pagefile.sys", FILE_ATTRIBUTE_SYSTEM, 9, kDate}, {"Users", kDossier, 0, kDate}}},
    {"C:\\mesures", {{"été.txt", 0x20, 0, 0}, {"essai 10.csv", 0x20, 5000000000ull, kDate + 19999999}, {"archives", kDossier, 0, kDate + 5}, {"Essai 2.csv", 0x20, 42, kDate - 1}, {"desktop.ini", FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM, 7, kDate}, {kLong, kDossier, 0, kDate}}},
    {"C:\\mesures\\archives", {}},
    {"C:\\mesures\\" + kLong, {{kLong, kDossier, 0, kDate}}},
    {"C:\\mesures\\" + kLong + "\\" + kLong, {{"au fond.txt", 0x20, 3, kDate}}},
    {"C:\\Users", {{"moi", kDossier, 0, kDate}}},
    {"C:\\Users\\moi", {}},
    {"D:\\", {}},
    {"\\\\serveur\\partage", {{"relevés", kDossier, 0, kDate}, {"a.txt", 0x20, 1, kDate}}},
    {"\\\\serveur\\partage\\relevés", {{"b.txt", 0x20, 1, kDate}}},
};
DWORD g_erreur = 0;

std::string minuscule(std::string s)
{
    for (char& c : s)
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c + 32);
    return s;
}
const std::vector<Fichier>* dossierDe(const std::string& chemin)
{
    for (const auto& kv : g_dossiers)
        if (minuscule(kv.first) == minuscule(chemin)) return &kv.second;
    return nullptr;
}
// Un chemin donné à Windows : au-delà de 260 caractères, il lui faut « \\?\ ». Rend le chemin sans ce préfixe ; vide : refusé.
std::string lu(LPCWSTR w)
{
    std::string s = etroit(w);
    const bool brut = s.rfind("\\\\?\\", 0) == 0;
    if (!brut && std::wcslen(w) >= MAX_PATH) {
        g_erreur = ERROR_PATH_NOT_FOUND;
        return std::string();
    }
    if (brut) {
        s = s.substr(4);
        if (s.rfind("UNC\\", 0) == 0) s = "\\\\" + s.substr(4);
        if (s.find('/') != std::string::npos || s.find("\\..") != std::string::npos) faute("« \\\\?\\ » devant un chemin à suivre : " + s);
    }
    return s;
}

struct Recherche {
    const std::vector<Fichier>* dossier;
    std::size_t rang;
    int points;   // « . » et « .. » encore à rendre
};
std::set<Recherche*> g_recherches;

bool rend(Recherche& r, WIN32_FIND_DATAW* vu)
{
    std::memset(vu, 0x5A, sizeof *vu);
    Fichier f;
    if (r.points > 0) f = {r.points-- == 2 ? "." : "..", kDossier, 0, kDate};
    else if (r.rang < r.dossier->size()) f = (*r.dossier)[r.rang++];
    else return false;
    vu->dwFileAttributes = f.attributs;
    vu->nFileSizeHigh = static_cast<DWORD>(f.taille >> 32);
    vu->nFileSizeLow = static_cast<DWORD>(f.taille & 0xFFFFFFFFu);
    vu->ftLastWriteTime.dwHighDateTime = static_cast<DWORD>(f.date >> 32);
    vu->ftLastWriteTime.dwLowDateTime = static_cast<DWORD>(f.date & 0xFFFFFFFFu);
    std::wcscpy(vu->cFileName, large(f.nom).c_str());
    return true;
}

// --- COM et la boîte -------------------------------------------------------------------------------------------------------------

constexpr Hr kOk = 0;
constexpr Hr kPanne = static_cast<Hr>(0x80004005u);           // E_FAIL
constexpr Hr kInattendu = static_cast<Hr>(0x8000FFFFu);       // E_UNEXPECTED
constexpr Hr kAbsent = static_cast<Hr>(0x80070002u);          // HRESULT_FROM_WIN32(ERROR_FILE_NOT_FOUND)
constexpr Hr kClasse = static_cast<Hr>(0x80040154u);          // REGDB_E_CLASSNOTREG
constexpr Hr kAnnule = static_cast<Hr>(0x800704C7u);          // HRESULT_FROM_WIN32(ERROR_CANCELLED)
constexpr Hr kMode = static_cast<Hr>(0x80010106u);            // RPC_E_CHANGED_MODE

int g_com = 0, g_objets = 0;
std::set<void*> g_memoire;
std::vector<std::string> g_appels;
std::string g_geste;
bool g_sansShell = false, g_sansClasse = false, g_comRefuse = false, g_sept = false;
void appel(const std::string& quoi) { g_appels.push_back(quoi); }

bool meme(const Guid& a, const Guid& b) { return std::memcmp(&a, &b, sizeof a) == 0; }
wchar_t* alloue(const std::wstring& w)
{
    wchar_t* p = static_cast<wchar_t*>(std::malloc((w.size() + 1) * sizeof(wchar_t)));
    std::wmemcpy(p, w.c_str(), w.size() + 1);
    g_memoire.insert(p);
    return p;
}

template <class T>
class Compte : public T {
public:
    Compte() { ++g_objets; }
    virtual ~Compte() { --g_objets; }
    Hr __stdcall QueryInterface(const Guid&, void**) override { return kPanne; }
    std::uint32_t __stdcall AddRef() override { return ++n_; }
    std::uint32_t __stdcall Release() override
    {
        const std::uint32_t reste = --n_;
        if (reste == 0) delete this;
        return reste;
    }

private:
    std::uint32_t n_ = 1;
};

class Element : public Compte<ShellItem> {
public:
    explicit Element(const std::string& chemin, bool fichier = true) : chemin_(chemin), fichier_(fichier) {}
    const std::string& chemin() const { return chemin_; }
    Hr __stdcall BindToHandler(void*, const Guid&, const Guid&, void**) override { return kPanne; }
    Hr __stdcall GetParent(ShellItem**) override { return kPanne; }
    Hr __stdcall GetDisplayName(std::uint32_t forme, wchar_t** nom) override
    {
        if (forme != 0x80058000u) faute("GetDisplayName sans SIGDN_FILESYSPATH");
        *nom = nullptr;
        if (!fichier_) return kPanne;
        *nom = alloue(large(chemin_));
        return kOk;
    }
    Hr __stdcall GetAttributes(std::uint32_t, std::uint32_t*) override { return kPanne; }
    Hr __stdcall Compare(ShellItem*, std::uint32_t, int*) override { return kPanne; }

private:
    std::string chemin_;
    bool fichier_;
};

class Boite : public Compte<FileDialog> {
public:
    explicit Boite(bool enregistre) { options_ = enregistre ? 0x2u | 0x800u : 0x800u | 0x1000u; }   // celles que Windows lui donne
    Hr __stdcall Show(HWND devant) override
    {
        char dit[80];
        std::snprintf(dit, sizeof dit, "montre devant 0x%zx, options 0x%x", static_cast<std::size_t>(reinterpret_cast<std::uintptr_t>(devant)), options_);
        appel(dit);
        return g_geste == "ferme" ? kAnnule : g_geste == "panne" ? kPanne : kOk;
    }
    Hr __stdcall SetFileTypes(std::uint32_t n, const FilterSpec* sortes) override
    {
        if (n == 0 || !sortes || typed_) return kInattendu;
        typed_ = true;
        std::string dit = "sortes";
        for (std::uint32_t k = 0; k < n; ++k) dit += " [" + etroit(sortes[k].name) + " = " + etroit(sortes[k].patterns) + "]";
        appel(dit);
        return kOk;
    }
    Hr __stdcall SetFileTypeIndex(std::uint32_t k) override
    {
        if (!typed_ || k == 0) faute("SetFileTypeIndex : le rang commence à 1, après SetFileTypes");
        appel("sorte " + std::to_string(k));
        return kOk;
    }
    Hr __stdcall GetFileTypeIndex(std::uint32_t*) override { return kPanne; }
    Hr __stdcall Advise(void*, std::uint32_t*) override { return kPanne; }
    Hr __stdcall Unadvise(std::uint32_t) override { return kPanne; }
    Hr __stdcall SetOptions(std::uint32_t options) override
    {
        options_ = options;
        return kOk;
    }
    Hr __stdcall GetOptions(std::uint32_t* options) override
    {
        *options = options_;
        return kOk;
    }
    Hr __stdcall SetDefaultFolder(ShellItem* dossier) override { return va("part au besoin de ", dossier); }
    Hr __stdcall SetFolder(ShellItem* dossier) override { return va("part de ", dossier); }
    Hr __stdcall GetFolder(ShellItem**) override { return kPanne; }
    Hr __stdcall GetCurrentSelection(ShellItem**) override { return kPanne; }
    Hr __stdcall SetFileName(const wchar_t* nom) override { return dit("nom ", nom); }
    Hr __stdcall GetFileName(wchar_t**) override { return kPanne; }
    Hr __stdcall SetTitle(const wchar_t* titre) override { return dit("titre ", titre); }
    Hr __stdcall SetOkButtonLabel(const wchar_t*) override { return kPanne; }
    Hr __stdcall SetFileNameLabel(const wchar_t*) override { return kPanne; }
    Hr __stdcall GetResult(ShellItem** out) override
    {
        *out = nullptr;
        if (g_geste == "rien") return kPanne;
        *out = new Element(g_geste.rfind("choisi ", 0) == 0 ? g_geste.substr(7) : "::{bibliothèque}", g_geste != "sans nom");
        return kOk;
    }
    Hr __stdcall AddPlace(ShellItem*, int) override { return kPanne; }
    Hr __stdcall SetDefaultExtension(const wchar_t* ext) override { return dit("extension ", ext); }
    Hr __stdcall Close(Hr) override { return kPanne; }
    Hr __stdcall SetClientGuid(const Guid&) override { return kPanne; }
    Hr __stdcall ClearClientData() override { return kPanne; }
    Hr __stdcall SetFilter(void*) override { return kPanne; }

private:
    static Hr dit(const char* quoi, const wchar_t* texte)
    {
        appel(quoi + etroit(texte));
        return kOk;
    }
    static Hr va(const char* quoi, ShellItem* dossier)
    {
        appel(quoi + static_cast<Element*>(dossier)->chemin());
        return kOk;
    }
    std::uint32_t options_;
    bool typed_ = false;
};

Hr __stdcall coInit(void* reserve, std::uint32_t mode)
{
    if (reserve || mode != 0x6) faute("CoInitializeEx sans COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE");
    if (g_comRefuse) return kMode;
    ++g_com;
    return kOk;
}
void __stdcall coUninit() { --g_com; }
Hr __stdcall cree(const Guid& classe, Unknown* dehors, std::uint32_t contexte, const Guid& iid, void** out)
{
    *out = nullptr;
    if (g_com != 1 || dehors || contexte != 1) faute("CoCreateInstance : hors de COM, agrégé, ou pas dans ce processus");
    const bool ouvre = meme(classe, {0xdc1c5a9c, 0xe88a, 0x4dde, {0xa5, 0xa1, 0x60, 0xf8, 0x2a, 0x20, 0xae, 0xf7}});
    const bool enregistre = meme(classe, {0xc0b4e2f3, 0xba21, 0x4773, {0x8d, 0xba, 0x33, 0x5e, 0xc9, 0x46, 0xeb, 0x8b}});
    if (g_sansClasse || (!ouvre && !enregistre)) return kClasse;
    if (!meme(iid, {0x42f85136, 0xdb7e, 0x439c, {0x85, 0xf1, 0xe4, 0x07, 0x5d, 0x13, 0x5f, 0xc8}})) faute("CoCreateInstance : pas IFileDialog");
    appel(ouvre ? "ouvrir" : "enregistrer");
    *out = static_cast<FileDialog*>(new Boite(enregistre));
    return kOk;
}
void __stdcall rendTexte(void* p)
{
    if (!p) return;
    if (!g_memoire.erase(p)) faute("CoTaskMemFree d'un texte inconnu");
    else std::free(p);
}
Hr __stdcall elementDe(const wchar_t* chemin, void* contexte, const Guid& iid, void** out)
{
    *out = nullptr;
    if (contexte || !meme(iid, {0x43826d1e, 0xe718, 0x42ee, {0xbc, 0x55, 0xa1, 0xe2, 0x61, 0xc3, 0x7b, 0xfe}})) faute("SHCreateItemFromParsingName : pas IShellItem");
    const std::string s = etroit(chemin);
    if (!dossierDe(s)) return kAbsent;
    *out = static_cast<ShellItem*>(new Element(s));
    return kOk;
}
// Le Bureau est dans OneDrive ; les Téléchargements ne sont nulle part.
Hr __stdcall connu(const Guid& dossier, DWORD drapeaux, HANDLE jeton, wchar_t** out)
{
    *out = nullptr;
    if (drapeaux || jeton) faute("SHGetKnownFolderPath avec des drapeaux");
    const std::uint32_t quel = dossier.a;
    if (quel == 0x374de290) return kAbsent;
    *out = alloue(quel == 0x5e6c858f ? L"C:\\Users\\moi" : quel == 0xb4bfcc3a ? L"C:\\Users\\moi\\OneDrive\\Bureau" : quel == 0xfdd39ad0 ? L"D:\\Documents" : L"?");
    return kOk;
}
int g_net = 0;
HANDLE __stdcall net(HANDLE echelle)
{
    if (echelle != reinterpret_cast<HANDLE>(static_cast<std::intptr_t>(-4))) faute("SetThreadDpiAwarenessContext : pas « par écran, version 2 »");
    if (g_com != 0) faute("la netteté se demande avant d'ouvrir la boîte");
    ++g_net;
    return reinterpret_cast<HANDLE>(static_cast<std::intptr_t>(-1));
}

const HMODULE kOle = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x8400));
const HMODULE kShell = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x8500));
const HMODULE kUser = reinterpret_cast<HMODULE>(static_cast<std::uintptr_t>(0x8600));
template <class F>
FARPROC fonction(F f)
{
    return reinterpret_cast<FARPROC>(reinterpret_cast<void (*)()>(f));
}

}  // namespace faux

using namespace faux;

// --- Les doublures de Windows ----------------------------------------------------------------------------------------------------

DWORD GetLastError() { return g_erreur; }

int MultiByteToWideChar(UINT cp, DWORD, LPCCH s, int n, LPWSTR out, int taille)
{
    if (cp != CP_UTF8) faute("MultiByteToWideChar sans CP_UTF8");
    const std::wstring w = large(std::string(s, static_cast<std::size_t>(n)));
    if (out && taille >= static_cast<int>(w.size())) std::wmemcpy(out, w.data(), w.size());
    return static_cast<int>(w.size());
}
int WideCharToMultiByte(UINT cp, DWORD, LPCWSTR w, int n, LPSTR out, int taille, LPCCH, LPBOOL)
{
    if (cp != CP_UTF8) faute("WideCharToMultiByte sans CP_UTF8");
    const std::string s = etroit(std::wstring(w, static_cast<std::size_t>(n)));
    if (out && taille >= static_cast<int>(s.size())) std::memcpy(out, s.data(), s.size());
    return static_cast<int>(s.size());
}

DWORD GetFullPathNameW(LPCWSTR demande, DWORD taille, LPWSTR out, LPWSTR* nom)
{
    if (nom) faute("GetFullPathNameW : le nom n'est pas demandé");
    std::string s = etroit(demande);
    std::replace(s.begin(), s.end(), '/', '\\');
    std::string racine;
    if (s.rfind("\\\\", 0) == 0) {
        const std::size_t serveur = s.find('\\', 2);
        const std::size_t partage = serveur == std::string::npos ? std::string::npos : s.find('\\', serveur + 1);
        racine = s.substr(0, partage);
        s = partage == std::string::npos ? std::string() : s.substr(partage + 1);
    } else if (s.size() >= 2 && s[1] == ':') {
        if (s.size() == 2) s = "C:\\mesures";       // « C: » : là où l'on est sur ce lecteur
        racine = s.substr(0, 2);
        s = s.substr(3);
    } else if (s.rfind("\\", 0) == 0) {
        racine = "C:";
        s = s.substr(1);
    } else {
        racine = "C:";
        s = "mesures\\" + s;
    }
    const bool ouvert = !s.empty() && s.back() == '\\';
    std::vector<std::string> morceaux;
    std::istringstream coupe(s);
    for (std::string m; std::getline(coupe, m, '\\');) {
        if (m.empty() || m == ".") continue;
        if (m != "..") morceaux.push_back(m);
        else if (!morceaux.empty()) morceaux.pop_back();
    }
    std::string plein = racine;
    for (const std::string& m : morceaux) plein += "\\" + m;
    if (morceaux.empty() && racine.size() == 2) plein += "\\";
    else if (ouvert && !morceaux.empty()) plein += "\\";
    const std::wstring w = large(plein);
    if (w.size() + 1 > taille) return static_cast<DWORD>(w.size() + 1);
    std::wmemcpy(out, w.c_str(), w.size() + 1);
    return static_cast<DWORD>(w.size());
}

DWORD GetFileAttributesW(LPCWSTR w)
{
    const std::string chemin = lu(w);
    if (chemin.empty()) return INVALID_FILE_ATTRIBUTES;
    if (chemin == "C:\\interdit" || dossierDe(chemin)) return kDossier;
    const std::size_t coupe = chemin.find_last_of('\\');
    const std::string ou = coupe == 2 ? chemin.substr(0, 3) : chemin.substr(0, coupe);
    if (const std::vector<Fichier>* d = dossierDe(ou))
        for (const Fichier& f : *d)
            if (minuscule(f.nom) == minuscule(chemin.substr(coupe + 1))) return f.attributs;
    g_erreur = ERROR_FILE_NOT_FOUND;
    return INVALID_FILE_ATTRIBUTES;
}

DWORD GetLogicalDrives() { return (1u << 2) | (1u << 3); }

HANDLE FindFirstFileExW(LPCWSTR w, FINDEX_INFO_LEVELS niveau, LPVOID vu, FINDEX_SEARCH_OPS sorte, LPVOID filtre, DWORD drapeaux)
{
    if (niveau != FindExInfoBasic || sorte != FindExSearchNameMatch || filtre || drapeaux != FIND_FIRST_EX_LARGE_FETCH) faute("FindFirstFileExW : ni noms courts, ni filtre, par grands paquets");
    std::string chemin = lu(w);
    if (chemin.empty()) return INVALID_HANDLE_VALUE;
    if (chemin.size() < 2 || chemin.compare(chemin.size() - 2, 2, "\\*") != 0) {
        faute("FindFirstFileExW sans « \\* » : " + chemin);
        return INVALID_HANDLE_VALUE;
    }
    chemin.resize(chemin.size() - 2);
    const bool racine = chemin.size() == 2 && chemin[1] == ':';
    if (racine) chemin += "\\";
    const auto refuse = [](DWORD pourquoi) {
        g_erreur = pourquoi;
        return INVALID_HANDLE_VALUE;
    };
    if (chemin == "C:\\interdit") return refuse(ERROR_ACCESS_DENIED);
    if (chemin.rfind("E:", 0) == 0) return refuse(21);                               // ERROR_NOT_READY
    if (chemin.find('|') != std::string::npos) return refuse(ERROR_INVALID_NAME);
    const std::vector<Fichier>* d = dossierDe(chemin);
    if (!d) return refuse(ERROR_PATH_NOT_FOUND);
    if (racine && d->empty()) return refuse(ERROR_FILE_NOT_FOUND);
    Recherche* r = new Recherche{d, 0, racine ? 0 : 2};
    rend(*r, static_cast<WIN32_FIND_DATAW*>(vu));
    g_recherches.insert(r);
    return r;
}
BOOL FindNextFileW(HANDLE h, WIN32_FIND_DATAW* vu)
{
    if (rend(*static_cast<Recherche*>(h), vu)) return TRUE;
    g_erreur = 18;                                                                   // ERROR_NO_MORE_FILES
    return FALSE;
}
BOOL FindClose(HANDLE h)
{
    Recherche* r = static_cast<Recherche*>(h);
    if (!g_recherches.erase(r)) faute("FindClose d'une recherche inconnue");
    else delete r;
    return TRUE;
}

UINT GetSystemDirectoryW(LPWSTR out, UINT taille)
{
    const std::wstring dir = L"C:\\Windows\\system32";
    if (taille <= dir.size()) return static_cast<UINT>(dir.size() + 1);
    std::wmemcpy(out, dir.c_str(), dir.size() + 1);
    return static_cast<UINT>(dir.size());
}
HMODULE LoadLibraryW(LPCWSTR chemin)
{
    const std::string p = etroit(chemin);
    if (p == "C:\\Windows\\system32\\ole32.dll") return kOle;
    if (p == "C:\\Windows\\system32\\shell32.dll") return g_sansShell ? nullptr : kShell;
    faute("bibliothèque inattendue : " + p);
    return nullptr;
}
HMODULE GetModuleHandleW(LPCWSTR nom)
{
    if (etroit(nom) != "user32.dll") faute("GetModuleHandleW inattendu");
    return kUser;
}
FARPROC GetProcAddress(HMODULE module, LPCSTR nom)
{
    const std::string n(nom);
    if (module == kOle && n == "CoInitializeEx") return fonction(&coInit);
    if (module == kOle && n == "CoUninitialize") return fonction(&coUninit);
    if (module == kOle && n == "CoCreateInstance") return fonction(&cree);
    if (module == kOle && n == "CoTaskMemFree") return fonction(&rendTexte);
    if (module == kShell && n == "SHCreateItemFromParsingName") return fonction(&elementDe);
    if (module == kShell && n == "SHGetKnownFolderPath") return fonction(&connu);
    if (module == kUser && n == "SetThreadDpiAwarenessContext") return g_sept ? nullptr : fonction(&net);
    faute("GetProcAddress inattendu : " + n);
    return nullptr;
}
HWND GetForegroundWindow() { return reinterpret_cast<HWND>(static_cast<std::uintptr_t>(0xF0)); }

// --- Les demandes ------------------------------------------------------------------------------------------------------------------

std::string repond(const std::vector<std::string>& d)
{
    const auto oui = [](bool b) { return std::string(b ? "true" : "false"); };
    if (d[0] == "liste") {
        const fl::disk::Listing l = fl::disk::list(d[1]);
        std::string lignes;
        for (const fl::disk::Entry& e : l.entries) lignes += (lignes.empty() ? "[" : ",[") + json(e.name) + "," + oui(e.folder) + "," + std::to_string(e.size) + "," + std::to_string(e.time) + "]";
        return "{\"error\":" + json(l.error) + ",\"path\":" + json(l.path) + ",\"parent\":" + json(l.parent) + ",\"top\":" + oui(l.top) + ",\"file\":" + json(l.file) + ",\"entries\":[" + lignes + "]}";
    }
    if (d[0] == "ici") return "{\"here\":" + json(fl::disk::here()) + ",\"sep\":" + json(std::string(1, fl::disk::tools().sep)) + ",\"box\":" + oui(fl::disk::tools().box) + "}";
    if (d[0] == "places") {
        std::string out;
        for (const fl::disk::Place& p : fl::disk::places()) out += (out.empty() ? "[" : ",[") + json(p.id) + "," + json(p.path) + "]";
        return "[" + out + "]";
    }
    if (d[0] == "boite") {
        g_appels.clear();
        g_geste = d[6];
        std::string chemin;
        std::string pourquoi;
        void* const devant = reinterpret_cast<void*>(static_cast<std::uintptr_t>(std::strtoul(d[5].c_str(), nullptr, 16)));
        const fl::disk::Picked rendu = fl::disk::tools().pick({d[1], d[2], fl::disk::kindsOf(d[3]), d[4]}, devant, chemin, pourquoi);
        std::string appels;
        for (const std::string& a : g_appels) appels += (appels.empty() ? "" : ",") + json(a);
        return "{\"how\":" + std::to_string(static_cast<int>(rendu)) + ",\"path\":" + json(chemin) + ",\"why\":" + json(pourquoi) + ",\"sharp\":" + std::to_string(g_net) + ",\"calls\":[" + appels + "]}";
    }
    return "null";
}

int main(int argc, char** argv)
{
    for (int k = 1; k < argc; ++k) {
        const std::string o(argv[k]);
        g_sansShell = g_sansShell || o == "--sans-shell";
        g_sansClasse = g_sansClasse || o == "--sans-classe";
        g_comRefuse = g_comRefuse || o == "--com-refuse";
        g_sept = g_sept || o == "--windows-7";
    }
    for (std::string ligne; std::getline(std::cin, ligne);) {
        std::vector<std::string> d;
        std::istringstream coupe(ligne);
        for (std::string champ; std::getline(coupe, champ, '\t');) d.push_back(champ);
        if (!ligne.empty() && ligne.back() == '\t') d.emplace_back();
        std::cout << repond(d) << "\n";
        if (g_com != 0) faute("COM reste ouvert");
        if (g_objets != 0) faute("des objets jamais rendus : " + std::to_string(g_objets));
        if (!g_memoire.empty()) faute("des textes jamais rendus");
        if (!g_recherches.empty()) faute("des recherches jamais fermées");
        std::cout << "fautes";
        for (const std::string& f : g_fautes) std::cout << " | " << f;
        std::cout << std::endl;
        g_fautes.clear();
    }
    return 0;
}
