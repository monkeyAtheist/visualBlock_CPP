// banc_bluetooth_windows.cpp — la branche Windows de bluetooth_transport.cpp (la famille Bluetooth, 0.54 ; la connexion
// GATT, 0.58), exécutée sous Linux contre un faux Windows : une fausse API Bluetooth (BluetoothApis.dll : deux radios, des
// appareils classiques connus ou trouvés par une recherche) et un faux WinRT (combase.dll : RoActivateInstance rend un
// faux BluetoothLEAdvertisementWatcher, qui émet des annonces sur un fil à lui, comme Windows, et ses données en
// sections ; RoGetActivationFactory rend un faux BluetoothLEDevice, une fausse GattSession et une fausse fabrique de
// tampons : des appareils GATT, leurs services, leurs caractéristiques, des opérations asynchrones qui finissent à leur
// heure, des notifications envoyées sur un fil à elles).
//
// Le faux surveille la discipline de qui l'appelle : une poignée de radio ou de recherche jamais refermée, une chaîne
// HSTRING jamais rendue, RoInitialize sans RoUninitialize, un objet COM rendu une fois de trop ou jamais (chaque objet
// est compté), un gestionnaire d'événement qui ne répond ni à IAgileObject ni à l'IID de son délégué, un gestionnaire
// encore inscrit quand le watcher est rendu, un watcher jamais arrêté, une taille de structure fausse… ; pour le GATT, un
// appel WinRT hors d'un fil ouvert en MTA, un résultat demandé avant la fin de son opération, une opération abandonnée
// sans Cancel, une notification jamais arrêtée, un gestionnaire ValueChanged jamais désinscrit, une session rendue sans
// MaintainConnection remis à faux ni Close, un appareil ou un service rendu sans Close, un appel après Close, un tampon
// trop court… autant de fautes qu'il compte, et que le banc veut à zéro. Une annonce peut arriver après remove_Received
// (WinRT le permet), une notification après remove_ValueChanged : l'état partagé doit leur survivre (ASan le voit).
//
//   g++ -std=c++17 -I resources -I tests/winstub tests/banc_bluetooth_windows.cpp resources/bluetooth_calc.cpp -pthread -o banc
//   ./banc [partie]
#include <algorithm>
#include <atomic>
#include <cctype>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <random>
#include <set>
#include <string>
#include <thread>
#include <vector>

#define _WIN32 1
#include "bluetooth_transport.cpp"
#undef _WIN32

namespace faux {

using namespace fl::bt;

int g_checks = 0;
bool g_echec = false;

void check(bool ok, const std::string& quoi)
{
    ++g_checks;
    if (!ok) {
        g_echec = true;
        std::printf("ÉCHEC : %s\n", quoi.c_str());
    }
}

std::mutex g_m;
std::vector<std::string> g_fautes;
std::vector<std::string> g_journal;   // ce que le faux a vu faire, dans l'ordre

void faute(const std::string& f)
{
    std::lock_guard<std::mutex> lock(g_m);
    g_fautes.push_back(f);
}
void note(const std::string& n)
{
    std::lock_guard<std::mutex> lock(g_m);
    g_journal.push_back(n);
}
bool vu(const std::string& n)
{
    std::lock_guard<std::mutex> lock(g_m);
    return std::find(g_journal.begin(), g_journal.end(), n) != g_journal.end();
}

// --- la scène -------------------------------------------------------------------------------------------------------

struct FauxAppareil {
    std::uint64_t adresse;
    std::u16string nom;
    std::uint32_t classe;
    bool connecte, connu, aPortee;   // connu : déjà vu par Windows ; à portée : la recherche le trouve
    SystemTime vu{2025, 6, 0, 1, 12, 0, 0, 0};
};

struct FausseAnnonce {
    double t;                                 // secondes après Start
    std::uint64_t adresse;
    std::int16_t rssi;
    int tx;                                   // −1000 : absente de ReceivedArgs2
    std::vector<std::pair<std::uint8_t, std::vector<std::uint8_t>>> sections;
};

struct Scene {
    bool sansApi = false;
    bool sansCombase = false;
    std::vector<std::pair<std::u16string, std::uint64_t>> radios = {{u"POSTE-Ü", 0x001A7DDA7113ULL}};
    std::vector<FauxAppareil> appareils;
    std::vector<FausseAnnonce> annonces;
    std::uint32_t erreurActivation = 0;       // un HRESULT d'échec de RoActivateInstance
    std::uint32_t erreurStart = 0;
    int arretAvecErreur = 0;                  // le watcher s'arrête seul après Start, avec cette BluetoothError
    bool sansArgs2 = false;                   // un Windows d'avant 2004
    bool tardive = false;                     // une annonce arrive après remove_Received
    bool exigeAgile = true;
    // le GATT (0.58)
    struct Carac {
        std::string uuid;                     // 128 bits
        std::uint32_t proprietes = 0;
        std::uint16_t poignee = 0;
        std::vector<std::uint8_t> valeur;
        std::int32_t statutLecture = 0;       // GattCommunicationStatus de la lecture
        int attLecture = -1;                  // son erreur ATT (ProtocolError), si elle en a une
        std::int32_t statutEcriture = 0;
        int attEcriture = -1;
        std::vector<std::pair<double, std::vector<std::uint8_t>>> notifications;   // après l'abonnement
    };
    struct Service {
        std::string uuid;
        std::uint16_t poignee = 0;
        std::int32_t statut = 0;              // celui de GetCharacteristics (3 : un service que Windows se réserve)
        std::vector<Carac> caracs;
    };
    struct Peripherique {
        std::uint64_t adresse = 0;
        std::u16string nom;
        bool connu = true;                    // FromBluetoothAddressAsync le rend sans l'avoir entendu
        int injoignables = 0;                 // les premières lectures des services rendent Unreachable
        double perteApres = -1;               // se déconnecte de lui-même, tant de secondes après la connexion
        std::vector<Service> services;
    };
    std::vector<Peripherique> peripheriques;
    double delaiAsync = 0.01;                 // la durée d'une opération asynchrone
    bool asyncMuet = false;                   // FromBluetoothAddressAsync ne finit jamais
    bool sansDevice3 = false;                 // un Windows d'avant 1703
    bool sansCarac3 = false;                  // sans IGattCharacteristic3 : les écritures sans résultat détaillé
    bool sansSession = false;
    bool notificationTardive = false;         // une notification arrive après remove_ValueChanged
};

Scene g_scene;

// --- les poignées : radios, recherches, événements, fils ----------------------------------------------------------

struct Poignee {
    std::string genre;   // radio, recherche-radio, recherche-appareil, événement, fil
    bool ouverte = true;
    // événement
    std::mutex m;
    std::condition_variable cv;
    bool signale = false;
    bool manuel = true;
    // fil
    std::thread fil;
    bool fini = false;
};

std::mutex g_pm;
std::map<void*, std::unique_ptr<Poignee>> g_poignees;
int g_compteur = 0;

void* nouvellePoignee(const std::string& genre)
{
    std::lock_guard<std::mutex> lock(g_pm);
    void* h = reinterpret_cast<void*>(static_cast<std::uintptr_t>(0x1000 + 0x10 * ++g_compteur));
    auto p = std::make_unique<Poignee>();
    p->genre = genre;
    g_poignees[h] = std::move(p);
    return h;
}

Poignee* poignee(void* h, const std::string& genre, const char* qui)
{
    std::lock_guard<std::mutex> lock(g_pm);
    const auto it = g_poignees.find(h);
    if (it == g_poignees.end() || !it->second->ouverte || (!genre.empty() && it->second->genre != genre)) {
        faute(std::string(qui) + " : poignée inconnue, refermée ou d'un autre genre (" + genre + ")");
        return nullptr;
    }
    return it->second.get();
}

thread_local DWORD g_derniere = 0;

// --- le faux WinRT ---------------------------------------------------------------------------------------------------

std::atomic<int> g_objets{0};          // les objets COM du faux encore vivants
std::atomic<int> g_chaines{0};         // les HSTRING non rendues
std::mutex g_rim;
std::map<std::thread::id, int> g_ro;   // RoInitialize par fil
std::string g_classe;                  // la classe activée

// Un objet COM du faux : compté, et gardé en vie (sans être détruit) jusqu'au bilan, pour qu'un Release de trop soit
// une faute et non un plantage.
template <class Base>
class Objet : public Base {
public:
    Objet() { ++g_objets; }
    std::uint32_t __stdcall AddRef() override { return ++refs_; }
    std::uint32_t __stdcall Release() override
    {
        const int r = --refs_;
        if (r < 0) faute(nom() + " : Release de trop");
        if (r == 0) --g_objets;
        return static_cast<std::uint32_t>(r < 0 ? 0 : r);
    }
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (!out) return kPointer;
        if (sameGuid(iid, kIidUnknown) || reconnait(iid)) {
            *out = this;
            AddRef();
            return 0;
        }
        *out = nullptr;
        return kNoInterface;
    }
    virtual bool reconnait(const Guid&) { return false; }
    virtual std::string nom() const { return "objet"; }
    int refs() const { return refs_; }

protected:
    std::atomic<int> refs_{1};
};

template <class Base>
class Insp : public Objet<Base> {
public:
    Hr __stdcall GetIids(std::uint32_t* n, Guid** g) override
    {
        *n = 0;
        *g = nullptr;
        return 0;
    }
    Hr __stdcall GetRuntimeClassName(void** s) override
    {
        *s = nullptr;
        return 0;
    }
    Hr __stdcall GetTrustLevel(std::int32_t* t) override
    {
        *t = 0;
        return 0;
    }
};

std::mutex g_gardem;
std::vector<std::unique_ptr<Unknown, void (*)(Unknown*)>>* g_garde = nullptr;   // jamais détruits avant le bilan

template <class T>
T* garde(T* p)
{
    std::lock_guard<std::mutex> lock(g_gardem);
    if (!g_garde) g_garde = new std::vector<std::unique_ptr<Unknown, void (*)(Unknown*)>>;
    g_garde->emplace_back(p, [](Unknown* u) { delete static_cast<T*>(u); });
    return p;
}

class FauxBuffer final : public Insp<WinBuffer> {
public:
    explicit FauxBuffer(std::vector<std::uint8_t> d) : d_(std::move(d)) {}
    Hr __stdcall get_Capacity(std::uint32_t* v) override
    {
        *v = static_cast<std::uint32_t>(d_.size());
        return 0;
    }
    Hr __stdcall get_Length(std::uint32_t* v) override
    {
        *v = static_cast<std::uint32_t>(d_.size());
        return 0;
    }
    Hr __stdcall put_Length(std::uint32_t) override { return kNoInterface; }
    std::string nom() const override { return "IBuffer"; }
    bool reconnait(const Guid& iid) override { return sameGuid(iid, kIidByteAccess); }
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (out && sameGuid(iid, kIidByteAccess)) {
            AddRef();
            *out = &acces_;
            return 0;
        }
        return Insp<WinBuffer>::QueryInterface(iid, out);
    }

private:
    // IBufferByteAccess, sur le même objet (le même compte)
    struct Acces final : BufferByteAccess {
        FauxBuffer* b;
        explicit Acces(FauxBuffer* x) : b(x) {}
        Hr __stdcall QueryInterface(const Guid& iid, void** out) override { return b->QueryInterface(iid, out); }
        std::uint32_t __stdcall AddRef() override { return b->AddRef(); }
        std::uint32_t __stdcall Release() override { return b->Release(); }
        Hr __stdcall Buffer(std::uint8_t** bytes) override
        {
            *bytes = b->d_.empty() ? nullptr : b->d_.data();
            return 0;
        }
    };
    std::vector<std::uint8_t> d_;
    Acces acces_{this};
};

class FausseSection final : public Insp<DataSection> {
public:
    FausseSection(std::uint8_t t, std::vector<std::uint8_t> d) : t_(t), d_(std::move(d)) {}
    Hr __stdcall get_DataType(std::uint8_t* v) override
    {
        *v = t_;
        return 0;
    }
    Hr __stdcall put_DataType(std::uint8_t) override { return kNoInterface; }
    Hr __stdcall get_Data(WinBuffer** v) override
    {
        *v = garde(new FauxBuffer(d_));
        return 0;
    }
    Hr __stdcall put_Data(WinBuffer*) override { return kNoInterface; }
    std::string nom() const override { return "DataSection"; }

private:
    std::uint8_t t_;
    std::vector<std::uint8_t> d_;
};

class FauxVecteur final : public Insp<SectionVector> {
public:
    explicit FauxVecteur(std::vector<std::pair<std::uint8_t, std::vector<std::uint8_t>>> s) : s_(std::move(s)) {}
    Hr __stdcall GetAt(std::uint32_t i, DataSection** item) override
    {
        if (i >= s_.size()) {
            faute("IVector::GetAt hors des bornes");
            return static_cast<Hr>(0x8000000B);   // E_BOUNDS
        }
        *item = garde(new FausseSection(s_[i].first, s_[i].second));
        return 0;
    }
    Hr __stdcall get_Size(std::uint32_t* n) override
    {
        *n = static_cast<std::uint32_t>(s_.size());
        return 0;
    }
    std::string nom() const override { return "IVector<DataSection>"; }

private:
    std::vector<std::pair<std::uint8_t, std::vector<std::uint8_t>>> s_;
};

class FausseAnnonceObj final : public Insp<Advertisement> {
public:
    explicit FausseAnnonceObj(std::vector<std::pair<std::uint8_t, std::vector<std::uint8_t>>> s) : s_(std::move(s)) {}
    Hr __stdcall get_Flags(void** v) override { return pasIci(v); }
    Hr __stdcall put_Flags(void*) override { return kNoInterface; }
    Hr __stdcall get_LocalName(void** v) override { return pasIci(v); }
    Hr __stdcall put_LocalName(void*) override { return kNoInterface; }
    Hr __stdcall get_ServiceUuids(void** v) override { return pasIci(v); }
    Hr __stdcall get_ManufacturerData(void** v) override { return pasIci(v); }
    Hr __stdcall get_DataSections(SectionVector** v) override
    {
        *v = garde(new FauxVecteur(s_));
        return 0;
    }
    std::string nom() const override { return "Advertisement"; }

private:
    Hr pasIci(void** v)
    {
        *v = nullptr;
        faute("une propriété de l'annonce que le transport n'a pas à lire");
        return kNoInterface;
    }
    std::vector<std::pair<std::uint8_t, std::vector<std::uint8_t>>> s_;
};

class FausseRef final : public Insp<ReferenceInt16> {
public:
    explicit FausseRef(std::int16_t v) : v_(v) {}
    Hr __stdcall get_Value(std::int16_t* v) override
    {
        *v = v_;
        return 0;
    }
    std::string nom() const override { return "IReference<INT16>"; }

private:
    std::int16_t v_;
};

class FauxArgs final : public Insp<ReceivedArgs> {
public:
    explicit FauxArgs(const FausseAnnonce& a) : a_(a) {}
    Hr __stdcall get_RawSignalStrengthInDBm(std::int16_t* v) override
    {
        *v = a_.rssi;
        return 0;
    }
    Hr __stdcall get_BluetoothAddress(std::uint64_t* v) override
    {
        *v = a_.adresse;
        return 0;
    }
    Hr __stdcall get_AdvertisementType(std::int32_t* v) override
    {
        *v = 0;
        return 0;
    }
    Hr __stdcall get_Timestamp(std::int64_t* v) override
    {
        *v = 0;
        return 0;
    }
    Hr __stdcall get_Advertisement(Advertisement** v) override
    {
        *v = garde(new FausseAnnonceObj(a_.sections));
        return 0;
    }
    std::string nom() const override { return "ReceivedEventArgs"; }
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (out && sameGuid(iid, kIidReceivedArgs2)) {
            if (g_scene.sansArgs2) {
                *out = nullptr;
                return kNoInterface;
            }
            AddRef();
            *out = &args2_;
            return 0;
        }
        return Insp<ReceivedArgs>::QueryInterface(iid, out);
    }

private:
    struct Args2 final : ReceivedArgs2 {
        FauxArgs* o;
        explicit Args2(FauxArgs* x) : o(x) {}
        Hr __stdcall QueryInterface(const Guid& iid, void** out) override { return o->QueryInterface(iid, out); }
        std::uint32_t __stdcall AddRef() override { return o->AddRef(); }
        std::uint32_t __stdcall Release() override { return o->Release(); }
        Hr __stdcall GetIids(std::uint32_t* n, Guid** g) override { return o->GetIids(n, g); }
        Hr __stdcall GetRuntimeClassName(void** s) override { return o->GetRuntimeClassName(s); }
        Hr __stdcall GetTrustLevel(std::int32_t* t) override { return o->GetTrustLevel(t); }
        Hr __stdcall get_BluetoothAddressType(std::int32_t* v) override
        {
            *v = 0;
            return 0;
        }
        Hr __stdcall get_TransmitPowerLevelInDBm(ReferenceInt16** v) override
        {
            *v = o->a_.tx == -1000 ? nullptr : garde(new FausseRef(static_cast<std::int16_t>(o->a_.tx)));
            return 0;
        }
    };
    FausseAnnonce a_;
    Args2 args2_{this};
};

class FauxArretArgs final : public Insp<StoppedArgs> {
public:
    explicit FauxArretArgs(int e) : e_(e) {}
    Hr __stdcall get_Error(std::int32_t* v) override
    {
        *v = e_;
        return 0;
    }
    std::string nom() const override { return "StoppedEventArgs"; }

private:
    int e_;
};

std::mutex g_entm;
std::set<std::uint64_t> g_entendus;   // les adresses que le faux watcher a fait entendre

void entendu(std::uint64_t a)
{
    std::lock_guard<std::mutex> lock(g_entm);
    g_entendus.insert(a);
}

class FauxWatcher final : public Insp<Watcher> {
public:
    std::string nom() const override { return "BluetoothLEAdvertisementWatcher"; }
    bool reconnait(const Guid& iid) override { return sameGuid(iid, kIidWatcher); }

    Hr __stdcall get_MinSamplingInterval(std::int64_t* v) override { return zero(v); }
    Hr __stdcall get_MaxSamplingInterval(std::int64_t* v) override { return zero(v); }
    Hr __stdcall get_MinOutOfRangeTimeout(std::int64_t* v) override { return zero(v); }
    Hr __stdcall get_MaxOutOfRangeTimeout(std::int64_t* v) override { return zero(v); }
    Hr __stdcall get_Status(std::int32_t* v) override
    {
        *v = 0;
        return 0;
    }
    Hr __stdcall get_ScanningMode(std::int32_t* v) override
    {
        *v = mode_;
        return 0;
    }
    Hr __stdcall put_ScanningMode(std::int32_t v) override
    {
        mode_ = v;
        note("ScanningMode " + std::to_string(v));
        return 0;
    }
    Hr __stdcall get_SignalStrengthFilter(void** v) override { return zero(v); }
    Hr __stdcall put_SignalStrengthFilter(void*) override { return 0; }
    Hr __stdcall get_AdvertisementFilter(void** v) override { return zero(v); }
    Hr __stdcall put_AdvertisementFilter(void*) override { return 0; }

    Hr __stdcall add_Received(Handler* h, Token* t) override { return inscrit(h, t, kIidReceivedHandler, recu_, "Received"); }
    Hr __stdcall remove_Received(Token t) override { return desinscrit(t, recu_, "Received"); }
    Hr __stdcall add_Stopped(Handler* h, Token* t) override { return inscrit(h, t, kIidStoppedHandler, arret_, "Stopped"); }
    Hr __stdcall remove_Stopped(Token t) override { return desinscrit(t, arret_, "Stopped"); }

    Hr __stdcall Start() override
    {
        note("Start");
        if (g_scene.erreurStart) return static_cast<Hr>(g_scene.erreurStart);
        if (!recu_.second || !arret_.second) faute("Start sans gestionnaires Received et Stopped");
        demarre_ = true;
        emetteur_ = std::thread([this] { emet(); });
        return 0;
    }
    Hr __stdcall Stop() override
    {
        note("Stop");
        if (!demarre_) return 0;
        {
            std::lock_guard<std::mutex> lock(m_);
            arretDemande_ = true;
        }
        cv_.notify_all();
        if (emetteur_.joinable()) emetteur_.join();
        demarre_ = false;
        // Stopped arrive sur un autre fil, comme sous Windows
        std::thread([this] { arrete(0); }).join();
        if (g_scene.tardive) {   // une annonce encore en route après la désinscription : sur un fil à part
            Handler* h = recu_.second;
            if (h) h->AddRef();
            tardif_ = std::thread([h] {
                std::this_thread::sleep_for(std::chrono::milliseconds(40));
                if (!h) return;
                FausseAnnonce a{0, 0xAABBCCDDEEFFULL, -70, -1000, {{0x09, {'T'}}}};
                FauxArgs* args = garde(new FauxArgs(a));
                h->Invoke(nullptr, static_cast<ReceivedArgs*>(args));
                args->Release();
                h->Release();
            });
        }
        return 0;
    }

    void finit()
    {
        if (tardif_.joinable()) tardif_.join();
        if (demarre_) faute("le watcher n'a jamais été arrêté (Stop)");
        if (recu_.second || arret_.second) faute("un gestionnaire est encore inscrit quand le watcher est rendu");
    }

private:
    Hr zero(void* v)
    {
        std::memset(v, 0, sizeof(void*));
        return 0;
    }
    Hr zero(std::int64_t* v)
    {
        *v = 0;
        return 0;
    }
    Hr inscrit(Handler* h, Token* t, const Guid& iid, std::pair<std::int64_t, Handler*>& place, const char* quoi)
    {
        if (!h || !t) return kPointer;
        void* p = nullptr;
        if (h->QueryInterface(iid, &p) < 0 || p == nullptr) faute(std::string(quoi) + " : le gestionnaire ne répond pas à l'IID de son délégué");
        else static_cast<Unknown*>(p)->Release();
        if (g_scene.exigeAgile) {
            p = nullptr;
            if (h->QueryInterface(kIidAgile, &p) < 0 || p == nullptr) faute(std::string(quoi) + " : le gestionnaire n'est pas agile (IAgileObject)");
            else static_cast<Unknown*>(p)->Release();
        }
        if (place.second) faute(std::string(quoi) + " : inscrit deux fois");
        h->AddRef();
        place = {++jeton_, h};
        t->value = place.first;
        return 0;
    }
    Hr desinscrit(Token t, std::pair<std::int64_t, Handler*>& place, const char* quoi)
    {
        if (!place.second || place.first != t.value) {
            faute(std::string(quoi) + " : désinscription d'un jeton inconnu");
            return 0;
        }
        place.second->Release();
        place.second = nullptr;
        return 0;
    }
    void emet()
    {
        const auto t0 = std::chrono::steady_clock::now();
        if (g_scene.arretAvecErreur) {
            arrete(g_scene.arretAvecErreur);
            return;
        }
        for (const FausseAnnonce& a : g_scene.annonces) {
            std::unique_lock<std::mutex> lock(m_);
            if (cv_.wait_until(lock, t0 + std::chrono::duration<double>(a.t), [this] { return arretDemande_; })) return;
            lock.unlock();
            entendu(a.adresse);
            FauxArgs* args = garde(new FauxArgs(a));
            if (recu_.second) recu_.second->Invoke(this, static_cast<ReceivedArgs*>(args));
            args->Release();
        }
    }
    void arrete(int erreur)
    {
        FauxArretArgs* args = garde(new FauxArretArgs(erreur));
        if (arret_.second) arret_.second->Invoke(this, static_cast<StoppedArgs*>(args));
        args->Release();
    }

    std::int32_t mode_ = 0;
    std::int64_t jeton_ = 100;
    std::pair<std::int64_t, Handler*> recu_{0, nullptr}, arret_{0, nullptr};
    bool demarre_ = false;
    bool arretDemande_ = false;
    std::mutex m_;
    std::condition_variable cv_;
    std::thread emetteur_, tardif_;
};

std::vector<FauxWatcher*> g_watchers;

// --- le faux GATT (0.58) ------------------------------------------------------------------------------------------------

// Un appel WinRT doit venir d'un fil ouvert en MTA.
void mta(const std::string& qui)
{
    std::lock_guard<std::mutex> lock(g_rim);
    if (g_ro[std::this_thread::get_id()] <= 0) g_fautes.push_back(qui + " appelé sur un fil sans RoInitialize");
}

// Un fil du faux, qui joue un fil de Windows (ouvert en MTA).
template <class F>
std::thread filWindows(F f)
{
    return std::thread([f] {
        {
            std::lock_guard<std::mutex> lock(g_rim);
            ++g_ro[std::this_thread::get_id()];
        }
        f();
        std::lock_guard<std::mutex> lock(g_rim);
        g_ro.erase(std::this_thread::get_id());
    });
}

Guid guidDe(const std::string& u)
{
    Guid g{};
    unsigned a = 0, b = 0, c = 0, d[8] = {};
    std::sscanf(u.c_str(), "%8x-%4x-%4x-%2x%2x-%2x%2x%2x%2x%2x%2x", &a, &b, &c, &d[0], &d[1], &d[2], &d[3], &d[4], &d[5], &d[6], &d[7]);
    g.d1 = a;
    g.d2 = static_cast<std::uint16_t>(b);
    g.d3 = static_cast<std::uint16_t>(c);
    for (int i = 0; i < 8; ++i) g.d4[i] = static_cast<std::uint8_t>(d[i]);
    return g;
}

// L'interface d'un objet du faux portée par une facette : même compte, mêmes interfaces.
template <class I, class O>
struct Facette : I {
    O* o;
    explicit Facette(O* x) : o(x) {}
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override { return o->QueryInterface(iid, out); }
    std::uint32_t __stdcall AddRef() override { return o->AddRef(); }
    std::uint32_t __stdcall Release() override { return o->Release(); }
    Hr __stdcall GetIids(std::uint32_t* n, Guid** g) override { return o->GetIids(n, g); }
    Hr __stdcall GetRuntimeClassName(void** s) override { return o->GetRuntimeClassName(s); }
    Hr __stdcall GetTrustLevel(std::int32_t* t) override { return o->GetTrustLevel(t); }
};

std::atomic<int> g_opsEnCours{0};   // les opérations rendues avant leur fin sans Cancel

// Une opération asynchrone du faux : finie à son heure (sans fil), son résultat rangé par GetResults.
class FausseOp final : public Insp<AsyncOp> {
public:
    using Livre = std::function<Hr(void*)>;
    FausseOp(std::string quoi, double delai, Livre livre, Hr erreur = 0, Unknown* tenu = nullptr)
        : quoi_(std::move(quoi)), fin_(std::chrono::steady_clock::now() + std::chrono::duration_cast<std::chrono::steady_clock::duration>(std::chrono::duration<double>(delai))),
          livre_(std::move(livre)), erreur_(erreur), tenu_(tenu)
    {
    }
    std::string nom() const override { return "IAsyncOperation (" + quoi_ + ")"; }
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (out && sameGuid(iid, kIidAsyncInfo)) {
            AddRef();
            *out = &info_;
            return 0;
        }
        return Insp<AsyncOp>::QueryInterface(iid, out);
    }
    std::uint32_t __stdcall Release() override
    {
        const std::uint32_t r = Insp<AsyncOp>::Release();
        if (r == 0 && statut() == kAsyncStarted && !annulee_) faute(quoi_ + " : opération rendue avant sa fin, sans Cancel");
        if (r == 0 && tenu_) {
            tenu_->Release();
            tenu_ = nullptr;
        }
        return r;
    }
    Hr __stdcall put_Completed(void*) override { return kNoInterface; }
    Hr __stdcall get_Completed(void**) override { return kNoInterface; }
    Hr __stdcall GetResults(void* r) override
    {
        mta(quoi_ + " : GetResults");
        if (fermee_) faute(quoi_ + " : GetResults après Close");
        if (statut() != kAsyncCompleted) {
            faute(quoi_ + " : GetResults avant la fin de l'opération");
            return static_cast<Hr>(0x8000000E);
        }
        return livre_(r);
    }

    std::int32_t statut() const
    {
        if (annulee_) return 2;
        if (std::chrono::steady_clock::now() < fin_) return kAsyncStarted;
        return erreur_ < 0 ? kAsyncError : kAsyncCompleted;
    }

private:
    struct Info final : Facette<AsyncInfo, FausseOp> {
        using Facette::Facette;
        Hr __stdcall get_Id(std::uint32_t* v) override
        {
            *v = 1;
            return 0;
        }
        Hr __stdcall get_Status(std::int32_t* v) override
        {
            mta(o->quoi_ + " : get_Status");
            *v = o->statut();
            return 0;
        }
        Hr __stdcall get_ErrorCode(Hr* v) override
        {
            *v = o->erreur_;
            return 0;
        }
        Hr __stdcall Cancel() override
        {
            note("Cancel " + o->quoi_);
            if (o->statut() == kAsyncStarted) o->annulee_ = true;
            return 0;
        }
        Hr __stdcall Close() override
        {
            if (o->statut() == kAsyncStarted) faute(o->quoi_ + " : Close d'une opération en cours");
            o->fermee_ = true;
            return 0;
        }
    };
    std::string quoi_;
    std::chrono::steady_clock::time_point fin_;
    Livre livre_;
    Hr erreur_;
    std::atomic<bool> annulee_{false};
    bool fermee_ = false;
    Unknown* tenu_;
    Info info_{this};
};

// Range un objet dans le résultat d'une opération (sa référence passe à l'appelant).
template <class T>
FausseOp::Livre livreObjet(T* p)
{
    return [p](void* r) {
        if (p) p->AddRef();
        *static_cast<T**>(r) = p;
        return Hr(0);
    };
}
FausseOp::Livre livreStatut(std::int32_t s)
{
    return [s](void* r) {
        *static_cast<std::int32_t*>(r) = s;
        return Hr(0);
    };
}
// Une opération qui rend cet objet ; elle garde sa première référence, et en donne une à l'appelant.
template <class T>
AsyncOp* op(const std::string& quoi, T* p, double delai = -1)
{
    return garde(new FausseOp(quoi, delai < 0 ? g_scene.delaiAsync : delai, livreObjet(p), 0, p));
}

class FausseRefU8 final : public Insp<ReferenceU8> {
public:
    explicit FausseRefU8(std::uint8_t v) : v_(v) {}
    Hr __stdcall get_Value(std::uint8_t* v) override
    {
        *v = v_;
        return 0;
    }
    std::string nom() const override { return "IReference<UINT8>"; }

private:
    std::uint8_t v_;
};

// Un tampon de la fabrique : sa capacité, sa longueur (que l'appelant fixe), ses octets.
class FauxTampon final : public Insp<WinBuffer> {
public:
    explicit FauxTampon(std::uint32_t capacite) : d_(capacite) {}
    Hr __stdcall get_Capacity(std::uint32_t* v) override
    {
        *v = static_cast<std::uint32_t>(d_.size());
        return 0;
    }
    Hr __stdcall get_Length(std::uint32_t* v) override
    {
        *v = longueur_;
        return 0;
    }
    Hr __stdcall put_Length(std::uint32_t v) override
    {
        if (v > d_.size()) {
            faute("IBuffer : une longueur plus grande que la capacité");
            return static_cast<Hr>(0x80070057);
        }
        longueur_ = v;
        return 0;
    }
    std::string nom() const override { return "IBuffer (fabrique)"; }
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (out && sameGuid(iid, kIidByteAccess)) {
            AddRef();
            *out = &acces_;
            return 0;
        }
        return Insp<WinBuffer>::QueryInterface(iid, out);
    }
    std::vector<std::uint8_t> octets() const { return std::vector<std::uint8_t>(d_.begin(), d_.begin() + longueur_); }

private:
    struct Acces final : BufferByteAccess {
        FauxTampon* b;
        explicit Acces(FauxTampon* x) : b(x) {}
        Hr __stdcall QueryInterface(const Guid& iid, void** out) override { return b->QueryInterface(iid, out); }
        std::uint32_t __stdcall AddRef() override { return b->AddRef(); }
        std::uint32_t __stdcall Release() override { return b->Release(); }
        Hr __stdcall Buffer(std::uint8_t** bytes) override
        {
            *bytes = b->d_.empty() ? nullptr : b->d_.data();
            return 0;
        }
    };
    std::vector<std::uint8_t> d_;
    std::uint32_t longueur_ = 0;
    Acces acces_{this};
};

class FausseFabriqueTampons final : public Insp<BufferFactory> {
public:
    std::string nom() const override { return "IBufferFactory"; }
    bool reconnait(const Guid& iid) override { return sameGuid(iid, kIidBufferFactory); }
    Hr __stdcall Create(std::uint32_t capacite, WinBuffer** v) override
    {
        mta("IBufferFactory::Create");
        *v = garde(new FauxTampon(capacite));
        return 0;
    }
};

class FauxPeripherique;

class FausseValeurArgs final : public Insp<RtValueChangedArgs> {
public:
    explicit FausseValeurArgs(std::vector<std::uint8_t> v) : v_(std::move(v)) {}
    Hr __stdcall get_CharacteristicValue(WinBuffer** v) override
    {
        *v = garde(new FauxBuffer(v_));
        return 0;
    }
    Hr __stdcall get_Timestamp(std::int64_t* v) override
    {
        *v = 0;
        return 0;
    }
    std::string nom() const override { return "GattValueChangedEventArgs"; }

private:
    std::vector<std::uint8_t> v_;
};

template <class T>
class FauxVue final : public Insp<VectorView> {
public:
    explicit FauxVue(std::vector<T*> v) : v_(std::move(v)) {}
    ~FauxVue()
    {
        for (T* p : v_) p->Release();
    }
    Hr __stdcall GetAt(std::uint32_t i, void** item) override
    {
        mta("IVectorView::GetAt");
        if (i >= v_.size()) {
            faute("IVectorView::GetAt hors des bornes");
            return static_cast<Hr>(0x8000000B);
        }
        v_[i]->AddRef();
        *item = v_[i];
        return 0;
    }
    Hr __stdcall get_Size(std::uint32_t* n) override
    {
        *n = static_cast<std::uint32_t>(v_.size());
        return 0;
    }
    std::string nom() const override { return "IVectorView"; }
    std::uint32_t __stdcall Release() override
    {
        const std::uint32_t r = Insp<VectorView>::Release();
        if (r == 0) {   // les éléments sont rendus avec la vue
            for (T* p : v_) p->Release();
            v_.clear();
        }
        return r;
    }

private:
    std::vector<T*> v_;
};

class FausseCarac final : public Insp<RtCharacteristic> {
public:
    FausseCarac(FauxPeripherique* p, Scene::Carac c) : c_(std::move(c)), p_(p) {}
    std::string nom() const override { return "GattCharacteristic " + c_.uuid.substr(4, 4); }
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (out && sameGuid(iid, kIidCharacteristic3)) {
            if (g_scene.sansCarac3) {
                *out = nullptr;
                return kNoInterface;
            }
            AddRef();
            *out = &c3_;
            return 0;
        }
        return Insp<RtCharacteristic>::QueryInterface(iid, out);
    }
    Hr __stdcall GetDescriptors(Guid, void**) override { return pasIci("GetDescriptors"); }
    Hr __stdcall get_CharacteristicProperties(std::uint32_t* v) override
    {
        mta("get_CharacteristicProperties");
        *v = c_.proprietes;
        return 0;
    }
    Hr __stdcall get_ProtectionLevel(std::int32_t*) override { return pasIci("ProtectionLevel"); }
    Hr __stdcall put_ProtectionLevel(std::int32_t) override { return pasIci("ProtectionLevel"); }
    Hr __stdcall get_UserDescription(void**) override { return pasIci("UserDescription"); }
    Hr __stdcall get_Uuid(Guid* v) override
    {
        *v = guidDe(c_.uuid);
        return 0;
    }
    Hr __stdcall get_AttributeHandle(std::uint16_t* v) override
    {
        *v = c_.poignee;
        return 0;
    }
    Hr __stdcall get_PresentationFormats(void**) override { return pasIci("PresentationFormats"); }
    Hr __stdcall ReadValueAsync(AsyncOp**) override { return pasIci("ReadValueAsync, qui lit dans le cache de Windows"); }
    Hr __stdcall ReadValueWithCacheModeAsync(std::int32_t mode, AsyncOp** v) override;
    Hr __stdcall WriteValueAsync(WinBuffer*, AsyncOp**) override { return pasIci("WriteValueAsync"); }
    Hr __stdcall WriteValueWithOptionAsync(WinBuffer* b, std::int32_t option, AsyncOp** v) override;
    Hr __stdcall ReadClientCharacteristicConfigurationDescriptorAsync(AsyncOp**) override { return pasIci("ReadClientCharacteristicConfigurationDescriptorAsync"); }
    Hr __stdcall WriteClientCharacteristicConfigurationDescriptorAsync(std::int32_t valeur, AsyncOp** v) override;
    Hr __stdcall add_ValueChanged(Handler* h, Token* t) override;
    Hr __stdcall remove_ValueChanged(Token t) override;

    // pour le faux
    Scene::Carac c_;
    FauxPeripherique* p_;
    std::mutex m_;
    Handler* gestionnaire_ = nullptr;
    std::int64_t jeton_ = 0;
    std::int32_t cccd_ = 0;
    std::vector<std::uint8_t> ecrit_;
    std::int32_t option_ = -1;
    std::vector<std::thread> fils_;
    bool arreter_ = false;

    Hr ecrire(WinBuffer* b, std::int32_t option, AsyncOp** v, bool detail);
    Hr descripteur(std::int32_t valeur, AsyncOp** v, bool detail);
    void finit()
    {
        {
            std::lock_guard<std::mutex> lock(m_);
            arreter_ = true;
        }
        for (std::thread& t : fils_)
            if (t.joinable()) t.join();
        if (gestionnaire_) faute(nom() + " : gestionnaire ValueChanged jamais désinscrit");
    }

private:
    Hr pasIci(const char* quoi)
    {
        faute(std::string("GattCharacteristic : ") + quoi + " n'a pas à être appelé");
        return kNoInterface;
    }
    struct Carac3 final : Facette<RtCharacteristic3, FausseCarac> {
        using Facette::Facette;
        Hr __stdcall GetDescriptorsAsync(AsyncOp**) override { return o->pasIci("GetDescriptorsAsync"); }
        Hr __stdcall GetDescriptorsWithCacheModeAsync(std::int32_t, AsyncOp**) override { return o->pasIci("GetDescriptorsWithCacheModeAsync"); }
        Hr __stdcall GetDescriptorsForUuidAsync(Guid, AsyncOp**) override { return o->pasIci("GetDescriptorsForUuidAsync"); }
        Hr __stdcall GetDescriptorsForUuidWithCacheModeAsync(Guid, std::int32_t, AsyncOp**) override { return o->pasIci("GetDescriptorsForUuidWithCacheModeAsync"); }
        Hr __stdcall WriteValueWithResultAsync(WinBuffer*, AsyncOp**) override { return o->pasIci("WriteValueWithResultAsync"); }
        Hr __stdcall WriteValueWithResultAndOptionAsync(WinBuffer* b, std::int32_t option, AsyncOp** v) override { return o->ecrire(b, option, v, true); }
        Hr __stdcall WriteClientCharacteristicConfigurationDescriptorWithResultAsync(std::int32_t valeur, AsyncOp** v) override { return o->descripteur(valeur, v, true); }
    };
    Carac3 c3_{this};
};

class FausseLecture final : public Insp<RtReadResult> {
public:
    FausseLecture(std::int32_t s, std::vector<std::uint8_t> v, int att) : s_(s), v_(std::move(v)), att_(att) {}
    std::string nom() const override { return "GattReadResult"; }
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (out && sameGuid(iid, kIidReadResult2)) {
            AddRef();
            *out = &r2_;
            return 0;
        }
        return Insp<RtReadResult>::QueryInterface(iid, out);
    }
    Hr __stdcall get_Status(std::int32_t* v) override
    {
        *v = s_;
        return 0;
    }
    Hr __stdcall get_Value(WinBuffer** v) override
    {
        *v = s_ == 0 ? garde(new FauxBuffer(v_)) : nullptr;
        return 0;
    }

private:
    struct R2 final : Facette<RtReadResult2, FausseLecture> {
        using Facette::Facette;
        Hr __stdcall get_ProtocolError(ReferenceU8** v) override
        {
            *v = o->att_ >= 0 ? garde(new FausseRefU8(static_cast<std::uint8_t>(o->att_))) : nullptr;
            return 0;
        }
    };
    std::int32_t s_;
    std::vector<std::uint8_t> v_;
    int att_;
    R2 r2_{this};
};

class FausseEcriture final : public Insp<RtWriteResult> {
public:
    FausseEcriture(std::int32_t s, int att) : s_(s), att_(att) {}
    std::string nom() const override { return "GattWriteResult"; }
    Hr __stdcall get_Status(std::int32_t* v) override
    {
        *v = s_;
        return 0;
    }
    Hr __stdcall get_ProtocolError(ReferenceU8** v) override
    {
        *v = att_ >= 0 ? garde(new FausseRefU8(static_cast<std::uint8_t>(att_))) : nullptr;
        return 0;
    }

private:
    std::int32_t s_;
    int att_;
};

class FausseResultCaracs final : public Insp<RtCharacteristicsResult> {
public:
    FausseResultCaracs(std::int32_t s, std::vector<FausseCarac*> c) : s_(s), c_(std::move(c)) {}
    std::string nom() const override { return "GattCharacteristicsResult"; }
    Hr __stdcall get_Status(std::int32_t* v) override
    {
        *v = s_;
        return 0;
    }
    Hr __stdcall get_ProtocolError(ReferenceU8** v) override
    {
        *v = nullptr;
        return 0;
    }
    Hr __stdcall get_Characteristics(VectorView** v) override
    {
        std::vector<RtCharacteristic*> l;
        for (FausseCarac* c : c_) {
            c->AddRef();
            l.push_back(c);
        }
        *v = garde(new FauxVue<RtCharacteristic>(l));
        return 0;
    }

private:
    std::int32_t s_;
    std::vector<FausseCarac*> c_;
};

class FauxService final : public Insp<RtService> {
public:
    FauxService(FauxPeripherique* p, const Scene::Service& s);
    std::string nom() const override { return "GattDeviceService " + s_.uuid.substr(4, 4); }
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (out && sameGuid(iid, kIidService3)) {
            AddRef();
            *out = &s3_;
            return 0;
        }
        if (out && sameGuid(iid, kIidClosable)) {
            AddRef();
            *out = &fermer_;
            return 0;
        }
        return Insp<RtService>::QueryInterface(iid, out);
    }
    Hr __stdcall GetCharacteristics(Guid, void**) override { return pasIci("GetCharacteristics"); }
    Hr __stdcall GetIncludedServices(Guid, void**) override { return pasIci("GetIncludedServices"); }
    Hr __stdcall get_DeviceId(void**) override { return pasIci("DeviceId"); }
    Hr __stdcall get_Uuid(Guid* v) override
    {
        *v = guidDe(s_.uuid);
        return 0;
    }
    Hr __stdcall get_AttributeHandle(std::uint16_t* v) override
    {
        *v = s_.poignee;
        return 0;
    }
    std::uint32_t __stdcall Release() override
    {
        const std::uint32_t r = Insp<RtService>::Release();
        if (r == 0)
            for (FausseCarac* c : caracs_) c->Release();
        return r;
    }
    Scene::Service s_;
    FauxPeripherique* p_;
    std::vector<FausseCarac*> caracs_;
    bool ferme_ = false;

private:
    Hr pasIci(const char* quoi)
    {
        faute(std::string("GattDeviceService : ") + quoi + " n'a pas à être appelé");
        return kNoInterface;
    }
    struct S3 final : Facette<RtService3, FauxService> {
        using Facette::Facette;
        Hr __stdcall get_DeviceAccessInformation(void**) override { return o->pasIci("DeviceAccessInformation"); }
        Hr __stdcall get_Session(Inspectable**) override { return o->pasIci("Session"); }
        Hr __stdcall get_SharingMode(std::int32_t*) override { return o->pasIci("SharingMode"); }
        Hr __stdcall RequestAccessAsync(AsyncOp**) override { return o->pasIci("RequestAccessAsync"); }
        Hr __stdcall OpenAsync(std::int32_t, AsyncOp**) override { return o->pasIci("OpenAsync"); }
        Hr __stdcall GetCharacteristicsAsync(AsyncOp**) override { return o->pasIci("GetCharacteristicsAsync, qui lit dans le cache de Windows"); }
        Hr __stdcall GetCharacteristicsWithCacheModeAsync(std::int32_t mode, AsyncOp** v) override;
    };
    struct Fermer final : Facette<Closable, FauxService> {
        using Facette::Facette;
        Hr __stdcall Close() override
        {
            mta("GattDeviceService::Close");
            o->ferme_ = true;
            return 0;
        }
    };
    S3 s3_{this};
    Fermer fermer_{this};
};

class FausseResultServices final : public Insp<RtServicesResult> {
public:
    FausseResultServices(std::int32_t s, std::vector<FauxService*> l) : s_(s), l_(std::move(l)) {}
    std::string nom() const override { return "GattDeviceServicesResult"; }
    Hr __stdcall get_Status(std::int32_t* v) override
    {
        *v = s_;
        return 0;
    }
    Hr __stdcall get_ProtocolError(ReferenceU8** v) override
    {
        *v = nullptr;
        return 0;
    }
    Hr __stdcall get_Services(VectorView** v) override
    {
        std::vector<RtService*> l;
        for (FauxService* s : l_) {
            s->AddRef();
            l.push_back(s);
        }
        *v = garde(new FauxVue<RtService>(l));
        return 0;
    }

private:
    std::int32_t s_;
    std::vector<FauxService*> l_;
};

class FausseSession final : public Insp<RtSession> {
public:
    std::string nom() const override { return "GattSession"; }
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (out && sameGuid(iid, kIidClosable)) {
            AddRef();
            *out = &fermer_;
            return 0;
        }
        return Insp<RtSession>::QueryInterface(iid, out);
    }
    Hr __stdcall get_DeviceId(Inspectable**) override { return kNoInterface; }
    Hr __stdcall get_CanMaintainConnection(std::uint8_t* v) override
    {
        mta("GattSession::CanMaintainConnection");
        *v = 1;
        return 0;
    }
    Hr __stdcall put_MaintainConnection(std::uint8_t v) override
    {
        mta("GattSession::MaintainConnection");
        if (ferme_) faute("GattSession : MaintainConnection après Close");
        maintenue_ = v != 0;
        note(std::string("MaintainConnection ") + (maintenue_ ? "1" : "0"));
        return 0;
    }
    Hr __stdcall get_MaintainConnection(std::uint8_t* v) override
    {
        *v = maintenue_ ? 1 : 0;
        return 0;
    }
    bool maintenue_ = false;
    bool ferme_ = false;

private:
    struct Fermer final : Facette<Closable, FausseSession> {
        using Facette::Facette;
        Hr __stdcall Close() override
        {
            mta("GattSession::Close");
            o->ferme_ = true;
            return 0;
        }
    };
    Fermer fermer_{this};
};

class FauxIdAppareil final : public Insp<Inspectable> {
public:
    std::string nom() const override { return "BluetoothDeviceId"; }
};

class FausseFabriqueSessions final : public Insp<RtSessionStatics> {
public:
    std::string nom() const override { return "IGattSessionStatics"; }
    bool reconnait(const Guid& iid) override { return sameGuid(iid, kIidSessionStatics); }
    Hr __stdcall FromDeviceIdAsync(Inspectable* id, AsyncOp** v) override;
};

class FauxPeripherique final : public Insp<RtLeDevice> {
public:
    explicit FauxPeripherique(const Scene::Peripherique& s) : s_(s), injoignables_(s.injoignables) {}
    std::string nom() const override { return "BluetoothLEDevice"; }
    Hr __stdcall QueryInterface(const Guid& iid, void** out) override
    {
        if (out && sameGuid(iid, kIidLeDevice3)) {
            if (g_scene.sansDevice3) {
                *out = nullptr;
                return kNoInterface;
            }
            AddRef();
            *out = &d3_;
            return 0;
        }
        if (out && sameGuid(iid, kIidLeDevice4)) {
            AddRef();
            *out = &d4_;
            return 0;
        }
        if (out && sameGuid(iid, kIidClosable)) {
            AddRef();
            *out = &fermer_;
            return 0;
        }
        return Insp<RtLeDevice>::QueryInterface(iid, out);
    }
    Hr __stdcall get_DeviceId(void**) override { return pasIci("DeviceId"); }
    Hr __stdcall get_Name(void** v) override
    {
        mta("BluetoothLEDevice::Name");
        ++g_chaines;
        *v = new std::u16string(s_.nom);
        return 0;
    }
    Hr __stdcall get_GattServices(void**) override { return pasIci("GattServices, la liste périmée"); }
    Hr __stdcall get_ConnectionStatus(std::int32_t* v) override
    {
        *v = perdu_ ? 0 : 1;
        return 0;
    }
    Hr __stdcall get_BluetoothAddress(std::uint64_t* v) override
    {
        *v = s_.adresse;
        return 0;
    }
    std::uint32_t __stdcall Release() override
    {
        const std::uint32_t r = Insp<RtLeDevice>::Release();
        if (r == 0)
            for (FauxService* s : services_) s->Release();
        return r;
    }
    Hr __stdcall GetGattService(Guid, void**) override { return pasIci("GetGattService"); }
    Hr __stdcall add_NameChanged(void*, Token*) override { return pasIci("NameChanged"); }
    Hr __stdcall remove_NameChanged(Token) override { return pasIci("NameChanged"); }
    Hr __stdcall add_GattServicesChanged(void*, Token*) override { return pasIci("GattServicesChanged"); }
    Hr __stdcall remove_GattServicesChanged(Token) override { return pasIci("GattServicesChanged"); }
    Hr __stdcall add_ConnectionStatusChanged(Handler* h, Token* t) override
    {
        mta("add_ConnectionStatusChanged");
        if (!h || !t) return kPointer;
        void* p = nullptr;
        if (h->QueryInterface(kIidStatusChangedHandler, &p) < 0 || !p) faute("ConnectionStatusChanged : le gestionnaire ne répond pas à l'IID de son délégué");
        else static_cast<Unknown*>(p)->Release();
        p = nullptr;
        if (h->QueryInterface(kIidAgile, &p) < 0 || !p) faute("ConnectionStatusChanged : le gestionnaire n'est pas agile");
        else static_cast<Unknown*>(p)->Release();
        std::lock_guard<std::mutex> lock(m_);
        if (statut_) faute("ConnectionStatusChanged : inscrit deux fois");
        h->AddRef();
        statut_ = h;
        t->value = 77;
        return 0;
    }
    Hr __stdcall remove_ConnectionStatusChanged(Token t) override
    {
        mta("remove_ConnectionStatusChanged");
        std::lock_guard<std::mutex> lock(m_);
        if (!statut_ || t.value != 77) {
            faute("ConnectionStatusChanged : désinscription d'un jeton inconnu");
            return 0;
        }
        statut_->Release();
        statut_ = nullptr;
        return 0;
    }

    // pour le faux
    Scene::Peripherique s_;
    std::mutex m_;
    std::atomic<bool> perdu_{false};
    bool ferme_ = false;
    int injoignables_ = 0;
    Handler* statut_ = nullptr;
    std::vector<FauxService*> services_;
    std::vector<std::thread> fils_;
    bool arreter_ = false;
    std::condition_variable cv_;
    bool connecte_ = false;

    void verifieOuvert(const std::string& qui)
    {
        if (ferme_) faute(qui + " après le Close de l'appareil");
    }
    void finit()
    {
        {
            std::lock_guard<std::mutex> lock(m_);
            arreter_ = true;
        }
        cv_.notify_all();
        for (std::thread& t : fils_)
            if (t.joinable()) t.join();
        for (FauxService* s : services_) {
            for (FausseCarac* c : s->caracs_) {
                c->finit();
                if (c->cccd_ != 0 && !perdu_) faute(c->nom() + " : notifications jamais arrêtées (descripteur à " + std::to_string(c->cccd_) + ")");
            }
            if (!s->ferme_ && connecte_) faute(s->nom() + " : service rendu sans Close");
        }
        if (statut_) faute("ConnectionStatusChanged jamais désinscrit");
        if (!ferme_ && connecte_) faute("BluetoothLEDevice rendu sans Close");
    }
    void connecte()   // les services ont été lus : la connexion est faite
    {
        if (connecte_) return;
        connecte_ = true;
        if (s_.perteApres >= 0) {
            fils_.push_back(filWindows([this] {
                std::unique_lock<std::mutex> lock(m_);
                if (cv_.wait_for(lock, std::chrono::duration<double>(s_.perteApres), [this] { return arreter_; })) return;
                perdu_ = true;
                Handler* h = statut_;
                if (h) h->AddRef();
                lock.unlock();
                note("perte de l'appareil");
                if (h) {
                    h->Invoke(static_cast<RtLeDevice*>(this), nullptr);
                    h->Release();
                }
            }));
        }
    }

private:
    Hr pasIci(const char* quoi)
    {
        faute(std::string("BluetoothLEDevice : ") + quoi + " n'a pas à être appelé");
        return kNoInterface;
    }
    struct D3 final : Facette<RtLeDevice3, FauxPeripherique> {
        using Facette::Facette;
        Hr __stdcall get_DeviceAccessInformation(void**) override { return o->pasIci("DeviceAccessInformation"); }
        Hr __stdcall RequestAccessAsync(AsyncOp**) override { return o->pasIci("RequestAccessAsync"); }
        Hr __stdcall GetGattServicesAsync(AsyncOp**) override { return o->pasIci("GetGattServicesAsync, qui lit dans le cache de Windows"); }
        Hr __stdcall GetGattServicesWithCacheModeAsync(std::int32_t mode, AsyncOp** v) override
        {
            mta("GetGattServicesWithCacheModeAsync");
            o->verifieOuvert("GetGattServicesWithCacheModeAsync");
            if (mode != kUncached) faute("les services lus dans le cache de Windows");
            note("GetGattServices");
            if (o->injoignables_ > 0 || o->perdu_) {
                --o->injoignables_;
                *v = op("GetGattServices", garde(new FausseResultServices(kGattUnreachable, {})));
                return 0;
            }
            if (o->services_.empty())
                for (const Scene::Service& s : o->s_.services) o->services_.push_back(garde(new FauxService(o, s)));
            o->connecte();
            *v = op("GetGattServices", garde(new FausseResultServices(kGattSuccess, o->services_)));
            return 0;
        }
    };
    struct D4 final : Facette<RtLeDevice4, FauxPeripherique> {
        using Facette::Facette;
        Hr __stdcall get_BluetoothDeviceId(Inspectable** v) override
        {
            *v = garde(new FauxIdAppareil);
            return 0;
        }
    };
    struct Fermer final : Facette<Closable, FauxPeripherique> {
        using Facette::Facette;
        Hr __stdcall Close() override
        {
            mta("BluetoothLEDevice::Close");
            o->ferme_ = true;
            note("Close de l'appareil");
            return 0;
        }
    };
    D3 d3_{this};
    D4 d4_{this};
    Fermer fermer_{this};
};

std::vector<FauxPeripherique*> g_peripheriques;
std::vector<FausseSession*> g_sessions;

FauxService::FauxService(FauxPeripherique* p, const Scene::Service& s) : s_(s), p_(p)
{
    for (const Scene::Carac& c : s.caracs) caracs_.push_back(garde(new FausseCarac(p, c)));
}

Hr __stdcall FauxService::S3::GetCharacteristicsWithCacheModeAsync(std::int32_t mode, AsyncOp** v)
{
    mta("GetCharacteristicsWithCacheModeAsync");
    o->p_->verifieOuvert("GetCharacteristicsWithCacheModeAsync");
    if (mode != kUncached) faute("les caractéristiques lues dans le cache de Windows");
    if (o->ferme_) faute(o->nom() + " : GetCharacteristics après Close");
    *v = op("GetCharacteristics", garde(new FausseResultCaracs(o->p_->perdu_ ? kGattUnreachable : o->s_.statut, o->s_.statut == 0 ? o->caracs_ : std::vector<FausseCarac*>())));
    return 0;
}

Hr __stdcall FausseCarac::ReadValueWithCacheModeAsync(std::int32_t mode, AsyncOp** v)
{
    mta("ReadValueWithCacheModeAsync");
    p_->verifieOuvert("ReadValueWithCacheModeAsync");
    if (mode != kUncached) faute("une valeur lue dans le cache de Windows");
    note("lecture " + c_.uuid.substr(4, 4));
    const std::int32_t s = p_->perdu_ ? kGattUnreachable : c_.statutLecture;
    if (s == kGattUnreachable) p_->perdu_ = true;   // injoignable : l'appareil est parti, et ne l'est plus pour rien
    *v = op("ReadValue", garde(new FausseLecture(s, c_.valeur, s == kGattProtocolError ? c_.attLecture : -1)));
    return 0;
}

Hr FausseCarac::ecrire(WinBuffer* b, std::int32_t option, AsyncOp** v, bool detail)
{
    mta("WriteValue");
    p_->verifieOuvert("WriteValue");
    std::uint32_t n = 0;
    b->get_Length(&n);
    FauxTampon* t = dynamic_cast<FauxTampon*>(static_cast<Insp<WinBuffer>*>(static_cast<WinBuffer*>(b)));
    ecrit_ = t ? t->octets() : std::vector<std::uint8_t>();
    if (!t) faute("WriteValue : un tampon qui ne vient pas de la fabrique");
    option_ = option;
    note("écriture " + c_.uuid.substr(4, 4) + " " + hexText(ecrit_.data(), ecrit_.size()) + " option " + std::to_string(option) + (detail ? " avec résultat" : ""));
    const std::int32_t s = p_->perdu_ ? kGattUnreachable : c_.statutEcriture;
    if (s == kGattUnreachable) p_->perdu_ = true;
    if (detail) *v = op("WriteValue", garde(new FausseEcriture(s, s == kGattProtocolError ? c_.attEcriture : -1)));
    else *v = garde(new FausseOp("WriteValue", g_scene.delaiAsync, livreStatut(s)));
    return 0;
}

Hr __stdcall FausseCarac::WriteValueWithOptionAsync(WinBuffer* b, std::int32_t option, AsyncOp** v) { return ecrire(b, option, v, false); }

Hr FausseCarac::descripteur(std::int32_t valeur, AsyncOp** v, bool detail)
{
    mta("WriteClientCharacteristicConfigurationDescriptor");
    p_->verifieOuvert("WriteClientCharacteristicConfigurationDescriptor");
    note("descripteur " + c_.uuid.substr(4, 4) + " " + std::to_string(valeur));
    if (valeur != 0) {
        const bool notif = (c_.proprietes & kPropNotify) != 0;
        if ((valeur == 1 && !notif) || (valeur == 2 && !(c_.proprietes & kPropIndicate))) faute(nom() + " : descripteur " + std::to_string(valeur) + " que la caractéristique n'offre pas");
        std::lock_guard<std::mutex> lock(m_);
        if (!gestionnaire_) faute(nom() + " : notifications activées sans gestionnaire ValueChanged");
    }
    const std::int32_t s = p_->perdu_ ? kGattUnreachable : 0;
    if (s == 0) cccd_ = valeur;
    if (s == 0 && valeur != 0 && !c_.notifications.empty()) {
        fils_.push_back(filWindows([this] {
            const auto t0 = std::chrono::steady_clock::now();
            for (const auto& n : c_.notifications) {
                std::this_thread::sleep_until(t0 + std::chrono::duration_cast<std::chrono::steady_clock::duration>(std::chrono::duration<double>(n.first)));
                Handler* h = nullptr;
                {
                    std::lock_guard<std::mutex> lock(m_);
                    if (arreter_ || cccd_ == 0) return;
                    h = gestionnaire_;
                    if (h) h->AddRef();
                }
                if (!h) continue;
                FausseValeurArgs* a = garde(new FausseValeurArgs(n.second));
                h->Invoke(static_cast<RtCharacteristic*>(this), static_cast<RtValueChangedArgs*>(a));
                a->Release();
                h->Release();
            }
        }));
    }
    if (detail) *v = op("WriteClientCharacteristicConfigurationDescriptor", garde(new FausseEcriture(s, -1)));
    else *v = garde(new FausseOp("WriteClientCharacteristicConfigurationDescriptor", g_scene.delaiAsync, livreStatut(s)));
    return 0;
}

Hr __stdcall FausseCarac::WriteClientCharacteristicConfigurationDescriptorAsync(std::int32_t valeur, AsyncOp** v) { return descripteur(valeur, v, false); }

Hr __stdcall FausseCarac::add_ValueChanged(Handler* h, Token* t)
{
    mta("add_ValueChanged");
    if (!h || !t) return kPointer;
    void* p = nullptr;
    if (h->QueryInterface(kIidValueChangedHandler, &p) < 0 || !p) faute("ValueChanged : le gestionnaire ne répond pas à l'IID de son délégué");
    else static_cast<Unknown*>(p)->Release();
    p = nullptr;
    if (h->QueryInterface(kIidAgile, &p) < 0 || !p) faute("ValueChanged : le gestionnaire n'est pas agile");
    else static_cast<Unknown*>(p)->Release();
    std::lock_guard<std::mutex> lock(m_);
    if (gestionnaire_) faute(nom() + " : ValueChanged inscrit deux fois");
    h->AddRef();
    gestionnaire_ = h;
    jeton_ = 500 + c_.poignee;
    t->value = jeton_;
    return 0;
}

Hr __stdcall FausseCarac::remove_ValueChanged(Token t)
{
    mta("remove_ValueChanged");
    Handler* h = nullptr;
    {
        std::lock_guard<std::mutex> lock(m_);
        if (!gestionnaire_ || t.value != jeton_) {
            faute(nom() + " : ValueChanged désinscrit d'un jeton inconnu");
            return 0;
        }
        h = gestionnaire_;
        gestionnaire_ = nullptr;
    }
    if (g_scene.notificationTardive) {   // une notification encore en route : elle arrive après la désinscription
        h->AddRef();
        fils_.push_back(filWindows([h, this] {
            std::this_thread::sleep_for(std::chrono::milliseconds(40));
            FausseValeurArgs* a = garde(new FausseValeurArgs({0x01, 0x02}));
            h->Invoke(static_cast<RtCharacteristic*>(this), static_cast<RtValueChangedArgs*>(a));
            a->Release();
            h->Release();
        }));
    }
    h->Release();
    return 0;
}

Hr __stdcall FausseFabriqueSessions::FromDeviceIdAsync(Inspectable* id, AsyncOp** v)
{
    mta("FromDeviceIdAsync");
    if (!id) faute("FromDeviceIdAsync sans identifiant");
    if (g_scene.sansSession) {
        *v = garde(new FausseOp("FromDeviceIdAsync", g_scene.delaiAsync, [](void*) { return Hr(0); }, static_cast<Hr>(0x80070490)));
        return 0;
    }
    FausseSession* s = garde(new FausseSession);
    g_sessions.push_back(s);
    *v = op("FromDeviceIdAsync", s);
    return 0;
}

class FausseFabriqueAppareils final : public Insp<RtLeDeviceStatics> {
public:
    std::string nom() const override { return "IBluetoothLEDeviceStatics"; }
    bool reconnait(const Guid& iid) override { return sameGuid(iid, kIidLeDeviceStatics); }
    Hr __stdcall FromIdAsync(void*, AsyncOp**) override
    {
        faute("FromIdAsync n'a pas à être appelé");
        return kNoInterface;
    }
    Hr __stdcall FromBluetoothAddressAsync(std::uint64_t adresse, AsyncOp** v) override
    {
        mta("FromBluetoothAddressAsync");
        note("FromBluetoothAddressAsync " + addressText(adresse));
        if (g_scene.asyncMuet) {
            *v = garde(new FausseOp("FromBluetoothAddressAsync", 1e9, livreObjet<RtLeDevice>(nullptr)));
            return 0;
        }
        for (const Scene::Peripherique& p : g_scene.peripheriques) {
            if (p.adresse != adresse) continue;
            bool entendu;
            {
                std::lock_guard<std::mutex> lock(g_entm);
                entendu = g_entendus.count(adresse) != 0;
            }
            if (!p.connu && !entendu) break;
            FauxPeripherique* d = garde(new FauxPeripherique(p));
            g_peripheriques.push_back(d);
            *v = op("FromBluetoothAddressAsync", static_cast<RtLeDevice*>(d));
            return 0;
        }
        *v = garde(new FausseOp("FromBluetoothAddressAsync", g_scene.delaiAsync, livreObjet<RtLeDevice>(nullptr)));
        return 0;
    }
    Hr __stdcall GetDeviceSelector(void**) override
    {
        faute("GetDeviceSelector n'a pas à être appelé");
        return kNoInterface;
    }
};

// --- les fonctions du faux BluetoothApis.dll et du faux combase.dll ------------------------------------------------

std::set<void*> g_radiosOuvertes;
int g_recherches = 0;   // les recherches d'appareils (avec inquiry)
int g_multiplicateur = 0;

void* __stdcall fauxFindFirstRadio(const RadioParams* p, void** radio)
{
    if (!p || p->size != sizeof(RadioParams)) {
        faute("BluetoothFindFirstRadio : dwSize faux");
        g_derniere = 87;
        return nullptr;
    }
    if (g_scene.radios.empty()) {
        g_derniere = ERROR_NO_MORE_ITEMS;
        return nullptr;
    }
    void* find = nouvellePoignee("recherche-radio");
    *radio = nouvellePoignee("radio");
    note("radio ouverte");
    return find;
}

std::map<void*, std::size_t> g_suite;   // la recherche de radios et la prochaine

std::int32_t __stdcall fauxFindNextRadio(void* find, void** radio)
{
    if (!poignee(find, "recherche-radio", "BluetoothFindNextRadio")) return 0;
    std::size_t& i = g_suite[find];
    if (++i >= g_scene.radios.size()) {
        g_derniere = ERROR_NO_MORE_ITEMS;
        return 0;
    }
    *radio = nouvellePoignee("radio");
    return 1;
}

std::int32_t __stdcall fauxFindRadioClose(void* find)
{
    Poignee* p = poignee(find, "recherche-radio", "BluetoothFindRadioClose");
    if (p) p->ouverte = false;
    return p != nullptr;
}

std::uint32_t __stdcall fauxRadioInfo(void* radio, RadioInfo* info)
{
    if (!poignee(radio, "radio", "BluetoothGetRadioInfo")) return 6;
    if (info->size != sizeof(RadioInfo)) {
        faute("BluetoothGetRadioInfo : dwSize faux");
        return 1306;
    }
    // la radio : son rang dans l'ordre des poignées
    std::size_t rang = 0;
    {
        std::lock_guard<std::mutex> lock(g_pm);
        std::size_t k = 0;
        for (auto& kv : g_poignees)
            if (kv.second->genre == "radio") {
                if (kv.first == radio) rang = k;
                ++k;
            }
    }
    rang %= g_scene.radios.size();
    const std::u16string& n = g_scene.radios[rang].first;
    std::memset(info->name, 0, sizeof info->name);
    std::memcpy(info->name, n.data(), n.size() * sizeof(char16_t));
    info->address.value = g_scene.radios[rang].second;
    return 0;
}

struct RechercheAppareils {
    std::vector<DeviceInfo> liste;
    std::size_t i = 0;
};
std::map<void*, RechercheAppareils> g_rech;

DeviceInfo infoDe(const FauxAppareil& a)
{
    DeviceInfo d;
    std::memset(&d, 0, sizeof d);
    d.size = sizeof d;
    d.address.value = a.adresse;
    d.deviceClass = a.classe;
    d.connected = a.connecte;
    d.remembered = a.connu;
    d.authenticated = a.connu;
    d.lastSeen = a.vu;
    std::memcpy(d.name, a.nom.data(), std::min<std::size_t>(a.nom.size(), 247) * sizeof(char16_t));
    return d;
}

void* __stdcall fauxFindFirstDevice(const SearchParams* p, DeviceInfo* info)
{
    if (!p || p->size != sizeof(SearchParams) || !info || info->size != sizeof(DeviceInfo)) {
        faute("BluetoothFindFirstDevice : dwSize faux");
        g_derniere = 1306;   // ERROR_REVISION_MISMATCH
        return nullptr;
    }
    if (p->radio && !poignee(p->radio, "radio", "BluetoothFindFirstDevice")) {
        g_derniere = 87;
        return nullptr;
    }
    std::vector<DeviceInfo> liste;
    if (p->issueInquiry) {
        if (p->timeoutMultiplier < 1 || p->timeoutMultiplier > 48) faute("BluetoothFindFirstDevice : cTimeoutMultiplier hors de 1 à 48");
        ++g_recherches;
        g_multiplicateur = p->timeoutMultiplier;
        std::this_thread::sleep_for(std::chrono::milliseconds(20 * p->timeoutMultiplier));   // le temps accéléré
        for (FauxAppareil& a : g_scene.appareils)
            if (a.aPortee) {
                a.vu.second = static_cast<std::uint16_t>((a.vu.second + 1) % 60);
                a.connu = true;
            }
    }
    for (const FauxAppareil& a : g_scene.appareils)
        if ((a.connu && (p->returnRemembered || p->returnAuthenticated)) || (a.connecte && p->returnConnected)) liste.push_back(infoDe(a));
    if (liste.empty()) {
        g_derniere = ERROR_NO_MORE_ITEMS;
        return nullptr;
    }
    void* find = nouvellePoignee("recherche-appareil");
    g_rech[find].liste = liste;
    *info = liste[0];
    g_rech[find].i = 1;
    return find;
}

std::int32_t __stdcall fauxFindNextDevice(void* find, DeviceInfo* info)
{
    if (!poignee(find, "recherche-appareil", "BluetoothFindNextDevice")) return 0;
    if (info->size != sizeof(DeviceInfo)) faute("BluetoothFindNextDevice : dwSize faux");
    RechercheAppareils& r = g_rech[find];
    if (r.i >= r.liste.size()) {
        g_derniere = ERROR_NO_MORE_ITEMS;
        return 0;
    }
    *info = r.liste[r.i++];
    return 1;
}

std::int32_t __stdcall fauxFindDeviceClose(void* find)
{
    Poignee* p = poignee(find, "recherche-appareil", "BluetoothFindDeviceClose");
    if (p) p->ouverte = false;
    return p != nullptr;
}

Hr __stdcall fauxRoInitialize(std::int32_t type)
{
    if (type != kMultithreaded) faute("RoInitialize : pas en MTA");
    std::lock_guard<std::mutex> lock(g_rim);
    ++g_ro[std::this_thread::get_id()];
    note("RoInitialize");
    return 0;
}

void __stdcall fauxRoUninitialize()
{
    std::lock_guard<std::mutex> lock(g_rim);
    if (--g_ro[std::this_thread::get_id()] < 0) faute("RoUninitialize de trop");
    note("RoUninitialize");
}

Hr __stdcall fauxCreateString(const char16_t* t, std::uint32_t n, void** s)
{
    ++g_chaines;
    *s = new std::u16string(t, n);
    return 0;
}

Hr __stdcall fauxDeleteString(void* s)
{
    if (!s) return 0;
    --g_chaines;
    delete static_cast<std::u16string*>(s);
    return 0;
}

Hr __stdcall fauxActivate(void* classId, Inspectable** out)
{
    {
        std::lock_guard<std::mutex> lock(g_rim);
        if (g_ro[std::this_thread::get_id()] <= 0) faute("RoActivateInstance sans RoInitialize sur ce fil");
    }
    const std::u16string& c = *static_cast<std::u16string*>(classId);
    g_classe.assign(c.begin(), c.end());
    if (g_scene.erreurActivation) {
        *out = nullptr;
        return static_cast<Hr>(g_scene.erreurActivation);
    }
    FauxWatcher* w = garde(new FauxWatcher);
    g_watchers.push_back(w);
    *out = w;
    return 0;
}

Hr __stdcall fauxGetFactory(void* classId, const Guid& iid, void** out)
{
    mta("RoGetActivationFactory");
    const std::u16string& c = *static_cast<std::u16string*>(classId);
    const std::string nom(c.begin(), c.end());
    note("fabrique " + nom);
    Unknown* f = nullptr;
    if (nom == "Windows.Devices.Bluetooth.BluetoothLEDevice") f = static_cast<RtLeDeviceStatics*>(garde(new FausseFabriqueAppareils));
    else if (nom == "Windows.Devices.Bluetooth.GenericAttributeProfile.GattSession") f = static_cast<RtSessionStatics*>(garde(new FausseFabriqueSessions));
    else if (nom == "Windows.Storage.Streams.Buffer") f = static_cast<BufferFactory*>(garde(new FausseFabriqueTampons));
    if (!f) {
        faute("RoGetActivationFactory d'une classe inattendue : " + nom);
        *out = nullptr;
        return static_cast<Hr>(0x80040154);
    }
    const Hr h = f->QueryInterface(iid, out);
    if (h < 0) faute("RoGetActivationFactory : la fabrique de " + nom + " ne répond pas à l'IID demandé");
    f->Release();
    return h;
}

const char16_t* __stdcall fauxStringBuffer(void* s, std::uint32_t* n)
{
    if (!s) {
        if (n) *n = 0;
        return u"";
    }
    const std::u16string& t = *static_cast<std::u16string*>(s);
    if (n) *n = static_cast<std::uint32_t>(t.size());
    return t.c_str();
}

const int kBt = 1, kCombase = 2;

template <class F>
FARPROC fonction(F f)
{
    return reinterpret_cast<FARPROC>(reinterpret_cast<void (*)()>(f));
}

// --- le bilan ---------------------------------------------------------------------------------------------------------

void bilan(const std::string& partie)
{
    for (FauxPeripherique* d : g_peripheriques) {
        d->finit();
        if (d->refs() != 0) faute("le BluetoothLEDevice n'a pas été rendu (" + std::to_string(d->refs()) + " références)");
    }
    for (FausseSession* s : g_sessions) {
        if (s->maintenue_) faute("la GattSession est rendue avec MaintainConnection vrai");
        if (!s->ferme_) faute("la GattSession est rendue sans Close");
    }
    for (FauxWatcher* w : g_watchers) {
        w->finit();
        if (w->refs() != 0) faute("le watcher n'a pas été rendu (" + std::to_string(w->refs()) + " références)");
    }
    // un fil de l'écoute encore en cours
    {
        std::lock_guard<std::mutex> lock(g_pm);
        for (auto& kv : g_poignees) {
            if (kv.second->genre == "fil" && kv.second->fil.joinable()) kv.second->fil.join();
            if (kv.second->ouverte && kv.second->genre != "fil" && kv.second->genre != "événement") g_fautes.push_back("une poignée jamais refermée : " + kv.second->genre);
            if (kv.second->ouverte && (kv.second->genre == "fil" || kv.second->genre == "événement")) g_fautes.push_back("un " + kv.second->genre + " jamais refermé");
        }
    }
    if (g_objets != 0) faute(std::to_string(g_objets.load()) + " objet(s) COM jamais rendus");
    if (g_chaines != 0) faute(std::to_string(g_chaines.load()) + " HSTRING jamais rendue(s)");
    {
        std::lock_guard<std::mutex> lock(g_rim);
        for (auto& kv : g_ro)
            if (kv.second != 0) g_fautes.push_back("RoInitialize sans RoUninitialize");
    }
    std::vector<std::string> f;
    {
        std::lock_guard<std::mutex> lock(g_m);
        f = g_fautes;
    }
    for (const std::string& x : f) std::printf("FAUTE (%s) : %s\n", partie.c_str(), x.c_str());
    check(f.empty(), partie + " : aucune faute du faux");
}

void remise()
{
    g_scene = Scene();
    g_fautes.clear();
    g_journal.clear();
    g_watchers.clear();
    g_peripheriques.clear();
    g_sessions.clear();
    {
        std::lock_guard<std::mutex> lock(g_entm);
        g_entendus.clear();
    }
    g_ro.clear();
    g_recherches = 0;
    g_multiplicateur = 0;
    g_suite.clear();
    g_rech.clear();
    {
        std::lock_guard<std::mutex> lock(g_pm);
        g_poignees.clear();
    }
    g_objets = 0;
    g_chaines = 0;
}

// --- les annonces de la scène --------------------------------------------------------------------------------------

std::vector<std::uint8_t> octets(const char* hex)
{
    std::vector<std::uint8_t> v;
    hexBytes(hex, v);
    return v;
}

FausseAnnonce balise(double t, std::int16_t rssi)
{
    return {t, 0xC0FFEE000001ULL, rssi, -12,
            {{0x01, {0x06}}, {0xFF, octets("4c000215f7826da64fa24e988024bc5b71e0893e0001000ac5")}, {0x03, {0xAA, 0xFE}}}};
}

FausseAnnonce reponse(double t, std::int16_t rssi)   // la réponse à la recherche : le nom
{
    return {t, 0xC0FFEE000001ULL, rssi, -1000, {{0x09, {'B', 'a', 'l', 'i', 's', 'e'}}, {0x0A, {0xF4}}}};
}

void sceneComplete()
{
    g_scene.radios = {{u"POSTE-Ü", 0x001A7DDA7113ULL}, {u"Clé USB", 0x00025B001234ULL}};
    g_scene.appareils = {
        {0x112233445566ULL, u"Casque", 0x240404, true, true, false},     // connu, connecté, pas à portée de recherche
        {0x778899AABBCCULL, u"Téléphone 😀", 0x5A020C, false, false, true},   // découvert par la recherche
        {0x0123456789ABULL, u"Ancien", 0x000104, false, true, false},    // connu, absent
    };
    g_scene.annonces = {balise(0.02, -61), reponse(0.04, -62), balise(0.08, -63),
                        {0.10, 0xD00DFEED0002ULL, -80, -1000, {{0x19, {0x41, 0x09}}, {0x16, octets("aafe10f8")}, {0x07, octets("9ecadc240ee5a9e093f3a3b50100406e")}}},
                        {0.12, 0, -50, -1000, {{0x09, {'?'}}}},   // anonyme : ignorée
                        balise(0.15, -59)};
}

// --- les parties ------------------------------------------------------------------------------------------------------

void partieAdaptateurs()
{
    sceneComplete();
    const std::vector<Adapter> a = adapters();
    check(a.size() == 2, "deux adaptateurs");
    if (a.size() == 2) {
        check(a[0].name == "POSTE-Ü" && a[0].address == "00:1A:7D:DA:71:13", "le premier : " + a[0].name + " " + a[0].address);
        check(a[1].name == "Clé USB" && a[1].address == "00:02:5B:00:12:34", "le second : " + a[1].name + " " + a[1].address);
    }
    check(pick(a, "Clé USB") == 1 && pick(a, "1") == 1 && pick(a, "00-02-5b-00-12-34") == 1, "le choix d'un adaptateur");
    bilan("adaptateurs");
    remise();
    g_scene.radios.clear();
    check(adapters().empty(), "aucune radio : liste vide");
    bool leve = false;
    try {
        scan("", 0.1, Transport::All);
    } catch (const Failure& e) {
        leve = std::string(e.what()).find("aucun adaptateur") != std::string::npos;
    }
    check(leve, "aucune radio : la recherche le dit");
    bilan("sans radio");
}

void partieRecherche()
{
    sceneComplete();
    const std::vector<Device> d = scan("", 0.25, Transport::All);
    std::map<std::string, Device> par;
    for (const Device& x : d) par[x.address] = x;
    check(d.size() == 4, "quatre appareils : " + std::to_string(d.size()));
    check(!d.empty() && d[0].address == "C0:FF:EE:00:00:01", "le plus fort d'abord");
    const Device& b = par["C0:FF:EE:00:00:01"];
    check(b.name == "Balise" && b.rssi == -59 && b.le && !b.classic && b.txPower == -12, "la balise : nom, dernier RSSI, BLE, puissance");
    const Device& t = par["77:88:99:AA:BB:CC"];
    check(t.name == "Téléphone 😀" && t.classic && !t.le && std::isnan(t.rssi) && categoryOf(t) == "téléphone", "le téléphone classique : " + t.name + " " + categoryOf(t));
    const Device& c = par["11:22:33:44:55:66"];
    check(c.name == "Casque" && std::isnan(c.rssi) && categoryOf(c) == "casque micro", "le casque connecté");
    const Device& m = par["D0:0D:FE:ED:00:02"];
    check(m.le && m.appearance == 0x0941 && categoryOf(m) == "écouteurs" && m.rssi == -80, "des écouteurs BLE (apparence) : " + categoryOf(m));
    check(par.count("01:23:45:67:89:AB") == 0, "l'appareil connu mais absent n'est pas compté");
    check(g_recherches == 1 && g_multiplicateur == 1, "une recherche classique, d'un multiplicateur 1 : " + std::to_string(g_multiplicateur));
    check(vu("ScanningMode 1") && vu("Start") && vu("Stop") && vu("RoUninitialize"), "l'écoute active, démarrée, arrêtée, WinRT refermé");
    check(g_classe == "Windows.Devices.Bluetooth.Advertisement.BluetoothLEAdvertisementWatcher", "la classe activée : " + g_classe);
    bilan("recherche");

    remise();
    sceneComplete();
    const std::vector<Device> c2 = scan("Clé USB", 3.0, Transport::Classic);
    check(c2.size() == 2 && !vu("Start"), "classique seul : pas d'écoute BLE, deux appareils");
    check(g_multiplicateur == 3, "3 s : un multiplicateur de 3 (3 × 1,28 s)");
    bilan("classique seul");

    remise();
    sceneComplete();
    const std::vector<Device> l2 = scan("", 0.2, Transport::Le);
    check(l2.size() == 2 && g_recherches == 0, "BLE seul : pas de recherche classique, deux appareils");
    bilan("BLE seul");
}

void partieMesure()
{
    sceneComplete();
    const Measure m = measure("", "Balise", 0.25);
    check(m.address == "C0:FF:EE:00:00:01" && m.name == "Balise", "trouvée par son nom, qui n'arrive qu'en deuxième annonce");
    check(m.samples.size() == 4, "quatre mesures : " + std::to_string(m.samples.size()));
    if (m.samples.size() == 4) check(m.samples[0].rssi == -61 && m.samples[3].rssi == -59 && m.samples[0].time < m.samples[3].time, "dans l'ordre");
    bilan("mesure");

    remise();
    sceneComplete();
    const Measure m2 = measure("", "d0:0d:fe:ed:00:02", 0.2);
    check(m2.samples.size() == 1 && m2.samples[0].rssi == -80 && m2.name.empty(), "par son adresse, sans nom");
    bilan("mesure par adresse");

    remise();
    sceneComplete();
    bool leve = false;
    try {
        measure("", "Casque", 0.2);
    } catch (const Failure& e) {
        leve = std::string(e.what()).find("classique") != std::string::npos;
    }
    check(leve, "un appareil classique : Windows n'en donne pas le RSSI");
    bilan("mesure d'un classique");

    remise();
    sceneComplete();
    const Measure m3 = measure("", "Inconnu", 0.1);
    check(m3.samples.empty() && m3.address.empty(), "un appareil jamais vu : vide");
    bilan("mesure d'un absent");
}

void partieAnnonces()
{
    sceneComplete();
    const std::vector<Advert> a = listen("", 0.25, "");
    check(a.size() == 5, "cinq annonces (l'anonyme écartée) : " + std::to_string(a.size()));
    if (a.size() == 5) {
        check(a[0].address == "C0:FF:EE:00:00:01" && a[0].name == "Balise" && a[0].rssi == -61 && a[0].txPower == -12, "la première : le nom connu ensuite");
        check(a[0].manufacturer == "4c000215f7826da64fa24e988024bc5b71e0893e0001000ac5", "les données du fabricant");
        check(a[0].uuids == "0000feaa-0000-1000-8000-00805f9b34fb", "l'UUID de 16 bits complété");
        check(a[1].txPower == -12 && a[1].manufacturer.empty(), "la réponse : la puissance de la section 0x0A, sans ReceivedArgs2");
        check(a[3].serviceData == "0000feaa-0000-1000-8000-00805f9b34fb=10f8" && a[3].uuids == "6e400001-b5a3-f393-e0a9-e50e24dcca9e",
              "les données de service, un UUID de 128 bits : " + a[3].serviceData + " " + a[3].uuids);
        const IBeacon b = ibeacon(a[0].manufacturer);
        check(b.valid && b.major == 1 && b.minor == 10 && b.power == -59, "un iBeacon");
        check(a[0].time < a[4].time, "dans l'ordre d'arrivée");
    }
    bilan("annonces");

    remise();
    sceneComplete();
    const std::vector<Advert> f = listen("", 0.25, "balise");
    check(f.size() == 4, "les annonces d'un appareil désigné par son nom (sans la casse) : " + std::to_string(f.size()));
    bilan("annonces filtrées");

    remise();
    sceneComplete();
    g_scene.sansArgs2 = true;
    const std::vector<Advert> s = listen("", 0.25, "C0-FF-EE-00-00-01");
    check(s.size() == 4 && std::isnan(s[0].txPower) && s[1].txPower == -12, "sans ReceivedArgs2 (avant Windows 10 2004) : la section 0x0A seule");
    bilan("sans ReceivedArgs2");
}

void partieRefus()
{
    struct Cas {
        const char* nom;
        std::function<void()> regle;
        const char* attendu;
    };
    const Cas cas[] = {
        {"radio éteinte", [] { g_scene.arretAvecErreur = 1; }, "éteint"},
        {"désactivé par l'utilisateur", [] { g_scene.arretAvecErreur = 7; }, "désactivé"},
        {"stratégie", [] { g_scene.arretAvecErreur = 5; }, "stratégie"},
        {"occupé", [] { g_scene.arretAvecErreur = 2; }, "occupée"},
        {"Windows 7", [] { g_scene.erreurActivation = 0x80040154u; }, "Windows 10"},
        {"accès refusé", [] { g_scene.erreurStart = 0x80070005u; }, "refuse"},
    };
    for (const Cas& c : cas) {
        remise();
        sceneComplete();
        c.regle();
        std::string message;
        try {
            listen("", 0.2, "");
        } catch (const Failure& e) {
            message = e.what();
        }
        check(message.find(c.attendu) != std::string::npos, std::string(c.nom) + " : « " + message + " »");
        bilan(c.nom);
    }
}

// Seules : l'API Bluetooth et WinRT sont cherchés une fois pour toutes.
void partieSansApi()
{
    sceneComplete();
    g_scene.sansApi = true;
    std::string message;
    try {
        adapters();
    } catch (const Failure& e) {
        message = e.what();
    }
    check(message.find("BluetoothApis.dll") != std::string::npos, "sans l'API Bluetooth : « " + message + " »");
    bilan("sans BluetoothApis");
}

void partieSansCombase()
{
    sceneComplete();
    g_scene.sansCombase = true;
    std::string message;
    try {
        listen("", 0.2, "");
    } catch (const Failure& e) {
        message = e.what();
    }
    check(message.find("combase") != std::string::npos, "sans combase.dll : « " + message + " »");
    bilan("sans combase");
}

void partieTardive()
{
    sceneComplete();
    g_scene.tardive = true;
    const std::vector<Advert> a = listen("", 0.2, "");
    check(a.size() == 5, "une annonce tardive n'entre pas dans le résultat");
    std::this_thread::sleep_for(std::chrono::milliseconds(120));   // qu'elle arrive, après la fin de listen
    bilan("annonce tardive");
}

void partieDurees()
{
    for (double s : {-1.0, 3601.0, std::nan("")}) {
        bool leve = false;
        try {
            scan("", s, Transport::All);
        } catch (const Failure&) {
            leve = true;
        }
        check(leve, "une durée hors de 0 à 3600 s : refusée");
    }
    check(multiplierOf(0) == 1 && multiplierOf(1.28) == 1 && multiplierOf(1.3) == 2 && multiplierOf(1000) == 48, "le multiplicateur de la recherche");
    bilan("durées");
}

// --- le GATT (0.58) --------------------------------------------------------------------------------------------------

const char* const kBase = "-0000-1000-8000-00805f9b34fb";

std::string u16(const char* court) { return std::string("0000") + court + kBase; }

Scene::Carac carac(const char* uuid, std::uint32_t proprietes, std::uint16_t poignee, const char* valeur = "")
{
    Scene::Carac c;
    c.uuid = std::strlen(uuid) == 4 ? u16(uuid) : uuid;
    c.proprietes = proprietes;
    c.poignee = poignee;
    c.valeur = octets(valeur);
    return c;
}

constexpr std::uint64_t kCardio = 0xC0FFEE000002ULL;

void sceneGatt()
{
    Scene::Peripherique p;
    p.adresse = kCardio;
    p.nom = u"Cardio";
    Scene::Service acces{u16("1800"), 0x0001, 0, {carac("2a00", kPropRead, 0x0003, "43617264696f")}};
    Scene::Service hid{u16("1812"), 0x0008, kGattAccessDenied, {carac("2a4d", kPropRead | kPropNotify, 0x000a, "00")}};
    Scene::Service batterie{u16("180f"), 0x0010, 0, {carac("2a19", kPropRead | kPropNotify, 0x0012, "57")}};
    Scene::Carac mesure = carac("2a37", kPropNotify, 0x0022);
    mesure.notifications = {{0.02, octets("1648")}, {0.04, octets("1649")}, {0.06, octets("164a")}};
    Scene::Carac commande = carac("2a39", kPropWrite, 0x0025);
    Scene::Carac secret = carac("2a38", kPropRead, 0x0027);
    secret.statutLecture = kGattProtocolError;
    secret.attLecture = 0x05;
    Scene::Service cardio{u16("180d"), 0x0020, 0, {secret, mesure, commande}};   // dans le désordre : rangées par poignée
    Scene::Carac rx = carac("6e400002-b5a3-f393-e0a9-e50e24dcca9e", kPropWrite | kPropWriteWithoutResponse, 0x0031);
    Scene::Carac tx = carac("6e400003-b5a3-f393-e0a9-e50e24dcca9e", kPropIndicate, 0x0033);
    tx.notifications = {{0.02, octets("4f4b")}};
    Scene::Service nus{"6e400001-b5a3-f393-e0a9-e50e24dcca9e", 0x0030, 0, {rx, tx}};
    p.services = {acces, hid, batterie, cardio, nus};
    g_scene.peripheriques = {p};
    // ce qu'entend l'écoute : l'appareil s'annonce, avec son nom
    g_scene.annonces = {{0.02, kCardio, -60, -1000, {{0x09, octets("43617264696f")}}}};
}

std::string leve(const std::function<void()>& f)
{
    try {
        f();
    } catch (const Failure& e) {
        return e.what();
    }
    return "(rien)";
}

bool contient(const std::string& s, const std::string& x) { return s.find(x) != std::string::npos; }

void partieGatt()
{
    sceneGatt();
    std::unique_ptr<Gatt> g = connect("", "C0:FF:EE:00:00:02", 2);
    check(g->name() == "Cardio" && g->address() == "C0:FF:EE:00:00:02", "le nom et l'adresse : " + g->name() + " " + g->address());
    const std::vector<Characteristic>& c = g->characteristics();
    std::string liste;
    for (const Characteristic& x : c) liste += shortUuid(x.uuid) + "/" + shortUuid(x.service) + "/" + std::to_string(x.properties) + " ";
    check(liste == "2a00/1800/2 2a19/180f/18 2a37/180d/16 2a39/180d/8 2a38/180d/2 6e400002-b5a3-f393-e0a9-e50e24dcca9e/6e400001-b5a3-f393-e0a9-e50e24dcca9e/12 "
                   "6e400003-b5a3-f393-e0a9-e50e24dcca9e/6e400001-b5a3-f393-e0a9-e50e24dcca9e/32 ",
          "les caractéristiques, rangées par poignée, sans le service réservé : " + liste);
    check(vu("MaintainConnection 1"), "la connexion maintenue");
    auto i = [&](const char* u) { return findCharacteristic(c, u, "", "Cardio"); };
    std::vector<std::uint8_t> v = g->read(i("2a00"));
    check(std::string(v.begin(), v.end()) == "Cardio", "le nom lu");
    v = g->read(i("2a19"));
    check(v.size() == 1 && v[0] == 0x57, "la batterie lue");
    const std::string e1 = leve([&] { g->read(i("2a38")); });
    check(contient(e1, "demande un appairage pour lire 2a38") && contient(e1, "Paramètres > Bluetooth"), "une lecture qui demande l'appairage : " + e1);
    const std::string e2 = leve([&] { g->read(i("2a37")); });
    check(contient(e2, "ne se lit pas : ses propriétés sont « notification »"), "une caractéristique qui ne se lit pas : " + e2);
    g->write(i("2a39"), {0x01}, true);
    check(vu("écriture 2a39 01 option 0 avec résultat"), "une écriture avec réponse");
    const std::string e3 = leve([&] { g->write(i("2a39"), {0x01}, false); });
    check(contient(e3, "ne s'écrit qu'avec réponse"), "une écriture sans réponse refusée : " + e3);
    g->write(i("6e400002-b5a3-f393-e0a9-e50e24dcca9e"), {0x41, 0x54, 0x0d}, false);
    check(vu("écriture 0002 41540d option 1 avec résultat"), "une écriture sans réponse");
    g->write(i("6e400002-b5a3-f393-e0a9-e50e24dcca9e"), {}, true);
    check(vu("écriture 0002  option 0 avec résultat"), "une écriture vide");
    const std::string e4 = leve([&] { std::vector<std::uint8_t> x; g->next(i("2a37"), 10, x); });
    check(contient(e4, "ne sont pas activées"), "attendre sans abonnement : " + e4);
    g->notify(i("2a37"), true);
    check(vu("descripteur 2a37 1"), "les notifications activées");
    std::vector<std::string> recu;
    for (int k = 0; k < 3; ++k) {
        std::vector<std::uint8_t> x;
        if (g->next(i("2a37"), 1000, x)) recu.push_back(hexText(x.data(), x.size()));
    }
    check(recu == std::vector<std::string>{"1648", "1649", "164a"}, "trois notifications, dans l'ordre");
    std::vector<std::uint8_t> x;
    check(!g->next(i("2a37"), 50, x), "puis plus rien");
    g->notify(i("6e400003-b5a3-f393-e0a9-e50e24dcca9e"), true);
    check(vu("descripteur 0003 2"), "les indications d'une caractéristique qui n'a que celles-ci");
    check(g->next(i("6e400003-b5a3-f393-e0a9-e50e24dcca9e"), 1000, x) && hexText(x.data(), x.size()) == "4f4b", "une indication reçue");
    g->notify(i("2a37"), false);
    check(vu("descripteur 2a37 0"), "les notifications arrêtées");
    g->close();
    check(vu("descripteur 0003 0") && vu("Close de l'appareil") && vu("MaintainConnection 0"), "à la fermeture : les indications arrêtées, la session et l'appareil fermés");
    const std::string e5 = leve([&] { g->read(i("2a19")); });
    check(contient(e5, "est déconnecté"), "après la fermeture : " + e5);
    g.reset();
    check(vu("RoUninitialize"), "le fil de la connexion referme WinRT");
    bilan("gatt");

    // fermé par sa destruction, notifications en cours
    remise();
    sceneGatt();
    {
        std::unique_ptr<Gatt> d = connect("", "c0-ff-ee-00-00-02", 2);
        d->notify(findCharacteristic(d->characteristics(), "2A37", "180D", "Cardio"), true);
    }
    check(vu("descripteur 2a37 0"), "détruite : les notifications arrêtées");
    bilan("gatt détruite");
}

void partieGattNom()
{
    sceneGatt();
    g_scene.peripheriques[0].connu = false;   // Windows ne le connaît qu'une fois entendu
    std::unique_ptr<Gatt> g = connect("", "cardio", 2);
    check(g->address() == "C0:FF:EE:00:00:02" && vu("Start"), "trouvé par son nom (sans la casse), après une écoute");
    g.reset();
    bilan("gatt par nom");

    remise();
    sceneGatt();
    g_scene.peripheriques[0].connu = false;
    std::unique_ptr<Gatt> a = connect("", "C0:FF:EE:00:00:02", 2);
    check(a && vu("Start"), "une adresse que Windows ne connaît pas : entendue d'abord, puis trouvée");
    a.reset();
    bilan("gatt adresse entendue");

    remise();
    sceneGatt();
    g_scene.annonces.clear();
    const std::string e = leve([] { connect("", "Absent", 0.3); });
    check(contient(e, "aucun appareil BLE « Absent » vu en 0.3 s"), "un nom jamais entendu : " + e);
    bilan("gatt absent");

    remise();
    sceneGatt();
    g_scene.annonces.clear();
    g_scene.peripheriques[0].connu = false;
    const std::string e2 = leve([] { connect("", "C0:FF:EE:00:00:02", 0.3); });
    check(contient(e2, "aucun appareil BLE « C0:FF:EE:00:00:02 » vu"), "une adresse jamais entendue : " + e2);
    bilan("gatt adresse absente");
}

void partieGattRefus()
{
    sceneGatt();
    g_scene.peripheriques[0].injoignables = 3;
    std::unique_ptr<Gatt> g = connect("", "C0:FF:EE:00:00:02", 3);
    check(g->characteristics().size() == 7, "joignable après trois essais");
    g.reset();
    bilan("gatt injoignable puis joignable");

    remise();
    sceneGatt();
    g_scene.peripheriques[0].injoignables = 1000;
    const std::string e = leve([] { connect("", "C0:FF:EE:00:00:02", 0.4); });
    check(contient(e, "ne répond pas en 0.4 s : hors de portée"), "jamais joignable : " + e);
    bilan("gatt injoignable");

    remise();
    sceneGatt();
    g_scene.asyncMuet = true;
    const std::string e2 = leve([] { connect("", "C0:FF:EE:00:00:02", 0.2); });
    check(contient(e2, "ne répond pas en 0.2 s") && vu("Cancel FromBluetoothAddressAsync"), "Windows muet : l'opération annulée : " + e2);
    bilan("gatt muet");

    remise();
    sceneGatt();
    g_scene.sansDevice3 = true;
    const std::string e3 = leve([] { connect("", "C0:FF:EE:00:00:02", 1); });
    check(contient(e3, "Windows 10 (version 1703)"), "un Windows trop ancien : " + e3);
    bilan("gatt Windows ancien");

    remise();
    sceneGatt();
    g_scene.sansCarac3 = true;
    g_scene.sansSession = true;
    std::unique_ptr<Gatt> s = connect("", "C0:FF:EE:00:00:02", 2);
    const std::size_t cmd = findCharacteristic(s->characteristics(), "2a39", "", "Cardio");
    s->write(cmd, {0x02}, true);
    check(vu("écriture 2a39 02 option 0") && !vu("MaintainConnection 1"), "sans IGattCharacteristic3 ni session : l'écriture simple");
    s->notify(findCharacteristic(s->characteristics(), "2a37", "", "Cardio"), true);
    s.reset();
    bilan("gatt sans les interfaces récentes");

    remise();
    sceneGatt();
    for (const char* mauvais : {"", "  "}) {
        const std::string m = leve([mauvais] { connect("", mauvais, 1); });
        check(contient(m, "n'est pas désigné"), "un appareil non désigné : " + m);
    }
    for (double s2 : {0.0, -1.0, 3601.0}) check(contient(leve([s2] { connect("", "Cardio", s2); }), "délai de connexion"), "un délai hors de ses bornes");
    bilan("gatt arguments");
}

void partieGattPerte()
{
    sceneGatt();
    g_scene.peripheriques[0].perteApres = 0.3;
    std::unique_ptr<Gatt> g = connect("", "C0:FF:EE:00:00:02", 2);
    const std::size_t m = findCharacteristic(g->characteristics(), "2a37", "", "Cardio");
    g->notify(m, true);
    std::vector<std::uint8_t> x;
    int recues = 0;
    std::string e;
    try {
        while (g->next(m, 1000, x)) ++recues;
    } catch (const Failure& f2) {
        e = f2.what();
    }
    check(recues == 3 && contient(e, "s'est déconnecté (hors de portée, éteint ?)"), "les valeurs reçues avant la perte, puis l'erreur : " + std::to_string(recues) + " " + e);
    const std::string e2 = leve([&] { g->read(findCharacteristic(g->characteristics(), "2a19", "", "Cardio")); });
    check(contient(e2, "s'est déconnecté"), "une lecture après la perte : " + e2);
    g.reset();
    bilan("gatt perte");
}

void partieGattTardive()
{
    sceneGatt();
    g_scene.notificationTardive = true;
    std::unique_ptr<Gatt> g = connect("", "C0:FF:EE:00:00:02", 2);
    const std::size_t m = findCharacteristic(g->characteristics(), "2a37", "", "Cardio");
    g->notify(m, true);
    g->notify(m, false);
    g.reset();
    std::this_thread::sleep_for(std::chrono::milliseconds(120));   // qu'elle arrive, connexion rendue
    bilan("gatt notification tardive");
}

// Le GATT tiré au hasard : un appareil aux services (dont certains que Windows se réserve), caractéristiques, propriétés,
// valeurs, statuts de lecture et d'écriture (refus, erreurs ATT, appareil injoignable) et notifications tirés au hasard, rendus
// dans le désordre ; des opérations au hasard, sur des UUID écrits de toutes les façons, parfois faux. Ce que chacune doit
// donner vient d'un modèle écrit ici ; après chaque tirage, le bilan du faux (références, gestionnaires, fils, session).
void partieGattHasard(int tirages, unsigned graine)
{
    struct Vue {   // une caractéristique telle que le programme doit la voir
        std::string uuid, service;
        std::uint32_t proprietes;
        const Scene::Carac* c;
        bool notifie = false;
        std::vector<std::string> file;
    };
    int ecarts = 0, operations = 0, erreurs = 0, caracs = 0;
    for (int t = 0; t < tirages; ++t) {
        if (t) remise();
        std::mt19937 rng(graine * 1000003u + static_cast<unsigned>(t));
        auto tire = [&](int a, int b) { return std::uniform_int_distribution<int>(a, b)(rng); };
        auto chance = [&](double p) { return std::uniform_real_distribution<double>(0.0, 1.0)(rng) < p; };
        auto octetsAuHasard = [&] {
            const int n = chance(0.95) ? std::vector<int>{0, 1, 1, 2, 2, 3, 4, 5, 8, 16, 20}[static_cast<std::size_t>(tire(0, 10))] : tire(21, 512);
            std::vector<std::uint8_t> v(static_cast<std::size_t>(n));
            for (auto& b : v) b = static_cast<std::uint8_t>(tire(0, 255));
            return v;
        };
        auto uuidAuHasard = [&] {
            char b[40];
            if (chance(0.6)) {
                static const char* const kConnus[] = {"2a00", "2a19", "2a37", "2a38", "2a39", "2a29", "2a1c", "2a18", "180f", "2a6e"};
                if (chance(0.5)) return u16(kConnus[tire(0, 9)]);
                std::snprintf(b, sizeof b, "%04x", static_cast<unsigned>(tire(0, 0xFFFF)));
                return u16(b);
            }
            std::snprintf(b, sizeof b, "%08x-%04x-%04x-%04x-%04x%08x", static_cast<unsigned>(rng()), static_cast<unsigned>(tire(0, 0xFFFF)),
                          static_cast<unsigned>(tire(0, 0xFFFF)), static_cast<unsigned>(tire(0, 0xFFFF)), static_cast<unsigned>(tire(0, 0xFFFF)),
                          static_cast<unsigned>(rng()));
            return std::string(b);
        };
        auto forme = [&](const std::string& u) {   // une façon de l'écrire : court, majuscules, 0x, accolades, sans tirets
            std::string up = u;
            for (char& ch : up) ch = static_cast<char>(std::toupper(static_cast<unsigned char>(ch)));
            std::string sans;
            for (char ch : u)
                if (ch != '-') sans += ch;
            std::vector<std::string> choix = {u, up, "{" + u + "}", sans};
            const std::string s = shortUuid(u);
            if (s.size() == 4) {
                std::string su = s;
                for (char& ch : su) ch = static_cast<char>(std::toupper(static_cast<unsigned char>(ch)));
                choix.insert(choix.end(), {s, su, "0x" + s, "0X" + su});
            }
            return choix[static_cast<std::size_t>(tire(0, static_cast<int>(choix.size()) - 1))];
        };
        auto statutAuHasard = [&](std::int32_t& statut, int& att) {
            const double k = std::uniform_real_distribution<double>(0.0, 1.0)(rng);
            statut = k < 0.75 ? kGattSuccess : k < 0.87 ? kGattProtocolError : k < 0.95 ? kGattAccessDenied : kGattUnreachable;
            static const int kAtt[] = {-1, 0x01, 0x02, 0x03, 0x05, 0x06, 0x08, 0x0C, 0x0D, 0x0E, 0x0F, 0x13, 0x14, 0x42, 0x80, 0x9F, 0xA0, 0xFC, 0xFE, 0xFF};
            att = statut == kGattProtocolError ? kAtt[tire(0, 19)] : -1;
        };

        // l'appareil : des services aux poignées croissantes, chacun ses caractéristiques, rendus dans le désordre
        Scene::Peripherique p;
        p.adresse = 0xC0FFEE123456ULL;
        p.nom = u"Hasard";
        std::vector<std::string> pris;
        int h = 1;
        for (int s = tire(1, 5); s > 0; --s) {
            Scene::Service sv;
            sv.uuid = chance(0.8) ? uuidAuHasard() : u16("180d");
            sv.poignee = static_cast<std::uint16_t>(h);
            h += 1 + tire(0, 3);
            const double k = std::uniform_real_distribution<double>(0.0, 1.0)(rng);
            sv.statut = k < 0.85 ? kGattSuccess : k < 0.95 ? kGattAccessDenied : kGattProtocolError;
            for (int c = tire(0, 5); c > 0; --c) {
                Scene::Carac ca;
                ca.uuid = !pris.empty() && chance(0.15) ? pris[static_cast<std::size_t>(tire(0, static_cast<int>(pris.size()) - 1))] : uuidAuHasard();
                pris.push_back(ca.uuid);
                ca.poignee = static_cast<std::uint16_t>(h);
                h += 2 + tire(0, 2);
                for (std::uint32_t bit = 1; bit <= 0x200; bit <<= 1)   // lire, écrire, notifier plus souvent que le reste
                    if (chance(bit == kPropRead ? 0.6 : bit == kPropWrite || bit == kPropNotify ? 0.5 : bit == kPropWriteWithoutResponse ? 0.4 : 0.25))
                        ca.proprietes |= bit;
                ca.valeur = octetsAuHasard();
                statutAuHasard(ca.statutLecture, ca.attLecture);
                statutAuHasard(ca.statutEcriture, ca.attEcriture);
                if (ca.proprietes & (kPropNotify | kPropIndicate))
                    for (int n = std::vector<int>{0, 1, 2, 3, 5, 8}[static_cast<std::size_t>(tire(0, 5))], k2 = 0; k2 < n; ++k2)
                        ca.notifications.push_back({0.001 * k2, octetsAuHasard()});
                sv.caracs.push_back(std::move(ca));
            }
            p.services.push_back(std::move(sv));
        }
        for (Scene::Service& sv : p.services) std::shuffle(sv.caracs.begin(), sv.caracs.end(), rng);
        std::shuffle(p.services.begin(), p.services.end(), rng);
        g_scene.peripheriques = {p};
        // ce que le programme doit voir : les caractéristiques des services que Windows rend, rangées par poignée
        std::vector<Vue> vues;
        for (const Scene::Service& sv : g_scene.peripheriques[0].services)
            if (sv.statut == kGattSuccess)
                for (const Scene::Carac& ca : sv.caracs) vues.push_back({ca.uuid, sv.uuid, ca.proprietes & 0xFF, &ca, false, {}});
        std::sort(vues.begin(), vues.end(), [](const Vue& a, const Vue& b) { return a.c->poignee < b.c->poignee; });
        caracs += static_cast<int>(vues.size());

        std::vector<std::string> journal;
        auto ecart = [&](const std::string& quoi) {
            journal.push_back(quoi);
            ++ecarts;
        };
        std::unique_ptr<Gatt> g;
        try {
            g = connect("", "C0:FF:EE:12:34:56", 2);
        } catch (const Failure& e) {
            ecart(std::string("connexion : ") + e.what());
        }
        if (g) {
            const std::vector<Characteristic>& lu = g->characteristics();
            bool pareil = lu.size() == vues.size() && g->name() == "Hasard";
            for (std::size_t k = 0; pareil && k < lu.size(); ++k)
                pareil = lu[k].uuid == vues[k].uuid && lu[k].service == vues[k].service && lu[k].properties == vues[k].proprietes;
            if (!pareil) ecart("les caractéristiques ne sont pas celles du modèle (" + std::to_string(lu.size()) + " au lieu de " + std::to_string(vues.size()) + ")");
            bool perdu = false;
            const std::string kPerdu = "l'appareil BLE « Hasard » s'est déconnecté (hors de portée, éteint ?) : « Connecter un appareil BLE » le reconnecte";
            auto refus = [&](std::int32_t statut, int att, const std::string& what) -> std::string {
                if (statut == kGattUnreachable) {
                    perdu = true;
                    return "l'appareil BLE « Hasard » ne répond plus (" + what + ") : hors de portée, éteint ? « Connecter un appareil BLE » le reconnecte";
                }
                if (statut == kGattAccessDenied)
                    return "Windows refuse " + ofAction(what) + " : un service que Windows se réserve (claviers, souris), ou l'accord de Paramètres > Confidentialité et sécurité";
                if (att >= 0 && attNeedsPairing(static_cast<std::uint8_t>(att)))
                    return "l'appareil BLE « Hasard » demande un appairage pour " + what + " : appairez-le d'abord (Paramètres > Bluetooth et appareils), puis reconnectez-le";
                if (att >= 0) {
                    char code[16];
                    std::snprintf(code, sizeof code, "0x%02x", static_cast<unsigned>(att));
                    const std::string tx = attErrorText(static_cast<std::uint8_t>(att));
                    return "l'appareil BLE « Hasard » refuse " + ofAction(what) + " : " + (tx.empty() ? std::string("erreur") : tx) + " (erreur ATT " + code + ")";
                }
                return "l'appareil BLE « Hasard » refuse " + ofAction(what) + " (erreur du protocole GATT)";
            };
            auto besoin = [&](const Vue& v, std::uint32_t bits, const char* quoi) -> std::string {
                if (v.proprietes & bits) return std::string();
                return "la caractéristique " + gattLabel(v.uuid) + " " + quoi + " : ses propriétés sont « " + propertiesText(v.proprietes) + " »";
            };
            auto essai = [&](const std::function<std::string()>& f) {
                try {
                    return f();
                } catch (const Failure& e) {
                    return std::string("erreur ") + e.what();
                }
            };
            for (int n = tire(5, 30); n > 0; --n) {
                ++operations;
                // la cible : une caractéristique, désignée par son UUID, avec ou sans son service ; ou un UUID que l'appareil n'a pas
                std::string u, s;
                if (vues.empty() || chance(0.08)) {
                    u = forme(uuidAuHasard());
                } else {
                    const Vue& v = vues[static_cast<std::size_t>(tire(0, static_cast<int>(vues.size()) - 1))];
                    u = forme(v.uuid);
                    const double k = std::uniform_real_distribution<double>(0.0, 1.0)(rng);
                    if (k >= 0.7) s = k < 0.9 ? forme(v.service) : forme(chance(0.5) ? vues[static_cast<std::size_t>(tire(0, static_cast<int>(vues.size()) - 1))].service : uuidAuHasard());
                }
                // le modèle de findCharacteristic
                const std::string nu = normalUuid(u), ns = s.empty() ? std::string() : normalUuid(s);
                Vue* v = nullptr;
                std::size_t i = 0;
                for (std::size_t k = 0; k < vues.size() && !v; ++k)
                    if (vues[k].uuid == nu && (ns.empty() || vues[k].service == ns)) v = &vues[i = k];
                const std::string absente = "erreur l'appareil « Hasard » n'a pas de caractéristique " + gattLabel(nu) + (ns.empty() ? std::string() : " dans le service " + gattLabel(ns)) +
                                            " : « Lister les caractéristiques » donne les siennes";
                auto trouve = [&] { return findCharacteristic(g->characteristics(), u, s, "Hasard"); };
                const int op = tire(0, 5);
                std::string attendu, obtenu, quoi;
                if (op <= 1) {   // lire
                    quoi = "lire " + u + "|" + s;
                    if (!v) attendu = absente;
                    else if (perdu) attendu = "erreur " + kPerdu;
                    else if (!besoin(*v, kPropRead, "ne se lit pas").empty()) attendu = "erreur " + besoin(*v, kPropRead, "ne se lit pas");
                    else if (v->c->statutLecture != kGattSuccess) attendu = "erreur " + refus(v->c->statutLecture, v->c->attLecture, "lire " + gattLabel(v->uuid));
                    else attendu = hexText(v->c->valeur.data(), v->c->valeur.size());
                    obtenu = essai([&] {
                        const std::vector<std::uint8_t> x = g->read(trouve());
                        return hexText(x.data(), x.size());
                    });
                } else if (op == 2) {   // écrire
                    const bool avec = chance(0.6);
                    const std::vector<std::uint8_t> valeur = octetsAuHasard();
                    quoi = "écrire " + u + "|" + s + (avec ? " avec réponse" : " sans réponse");
                    if (!v) attendu = absente;
                    else if (perdu) attendu = "erreur " + kPerdu;
                    else if (!(v->proprietes & (avec ? kPropWrite : kPropWriteWithoutResponse))) {
                        if (v->proprietes & (kPropWrite | kPropWriteWithoutResponse))
                            attendu = "erreur la caractéristique " + gattLabel(v->uuid) + (avec ? " ne s'écrit que sans réponse : mettez « avec réponse ? » à faux"
                                                                                          : " ne s'écrit qu'avec réponse : mettez « avec réponse ? » à vrai");
                        else attendu = "erreur " + besoin(*v, avec ? kPropWrite : kPropWriteWithoutResponse, "ne s'écrit pas");
                    } else if (v->c->statutEcriture != kGattSuccess) attendu = "erreur " + refus(v->c->statutEcriture, v->c->attEcriture, "écrire " + gattLabel(v->uuid));
                    else attendu = "ok";
                    obtenu = essai([&] {
                        g->write(trouve(), valeur, avec);
                        return std::string("ok");
                    });
                } else if (op <= 4) {   // activer ou arrêter les notifications
                    const bool on = chance(0.7);
                    quoi = std::string(on ? "activer" : "arrêter") + " les notifications de " + u + "|" + s;
                    bool demarre = false;
                    if (!v) attendu = absente;
                    else if (perdu) attendu = "erreur " + kPerdu;
                    else if (on == v->notifie) attendu = "ok";
                    else if (on && !besoin(*v, kPropNotify | kPropIndicate, "n'envoie ni notifications ni indications").empty())
                        attendu = "erreur " + besoin(*v, kPropNotify | kPropIndicate, "n'envoie ni notifications ni indications");
                    else {
                        attendu = "ok";
                        v->notifie = on;
                        if (on) {
                            demarre = true;
                            for (const auto& x : v->c->notifications) v->file.push_back(hexText(x.second.data(), x.second.size()));
                        }
                    }
                    obtenu = essai([&] {
                        g->notify(trouve(), on);
                        return std::string("ok");
                    });
                    if (demarre && obtenu == "ok") {   // les valeurs arrivent dans les millisecondes qui suivent : on les compte toutes
                        std::this_thread::sleep_for(std::chrono::milliseconds(150));
                        std::vector<std::string> recu;
                        std::vector<std::uint8_t> x;
                        while (g->next(i, 0, x)) recu.push_back(hexText(x.data(), x.size()));
                        if (recu != v->file) ecart(quoi + " : " + std::to_string(recu.size()) + " valeurs reçues au lieu de " + std::to_string(v->file.size()));
                        v->file.clear();
                    }
                } else {   // attendre
                    const int ms = std::vector<int>{0, 5, 30}[static_cast<std::size_t>(tire(0, 2))];
                    quoi = "attendre " + u + "|" + s;
                    if (!v) attendu = absente;
                    else if (!v->file.empty()) {
                        attendu = v->file.front();
                        v->file.erase(v->file.begin());
                    } else if (perdu) attendu = "erreur " + kPerdu;
                    else if (!v->notifie) attendu = "erreur les notifications de " + gattLabel(v->uuid) + " ne sont pas activées : « Activer les notifications » d'abord";
                    else attendu = "rien";
                    obtenu = essai([&] {
                        std::vector<std::uint8_t> x;
                        return g->next(trouve(), ms, x) ? hexText(x.data(), x.size()) : std::string("rien");
                    });
                }
                if (attendu.compare(0, 7, "erreur ") == 0) ++erreurs;
                if (obtenu != attendu) ecart(quoi + " : « " + obtenu + " » au lieu de « " + attendu + " »");
            }
            if (chance(0.5)) g->close();
            g.reset();
        }
        if (!journal.empty()) {
            std::printf("tirage %d (graine %u) :\n", t, graine);
            for (std::size_t k = 0; k < journal.size() && k < 8; ++k) std::printf("  %s\n", journal[k].c_str());
        }
        bilan("gatt au hasard, tirage " + std::to_string(t));
    }
    std::printf("gatt au hasard : %d tirages, %d caractéristiques, %d opérations (%d erreurs attendues), %d écarts\n", tirages, caracs, operations, erreurs, ecarts);
    check(ecarts == 0, "gatt au hasard : aucun écart avec le modèle");
}

void essaie(const std::string& nom, const std::function<void()>& f)
{
    remise();
    try {
        f();
    } catch (const std::exception& e) {
        check(false, nom + " : exception « " + e.what() + " »");
        bilan(nom);
    }
}

}  // namespace faux

// --- les fonctions de Windows que le transport appelle ----------------------------------------------------------

using namespace faux;

UINT GetSystemDirectoryW(LPWSTR buffer, UINT size)
{
    const wchar_t* d = L"C:\\Windows\\system32";
    const UINT n = static_cast<UINT>(std::wcslen(d));
    if (size <= n) return n + 1;
    std::wcscpy(buffer, d);
    return n;
}

HMODULE LoadLibraryW(LPCWSTR path)
{
    const std::wstring p = path;
    if (p.find(L"C:\\Windows\\system32\\") != 0) faute("une bibliothèque chargée sans le chemin du système");
    if (p.find(L"BluetoothApis.dll") != std::wstring::npos || p.find(L"bthprops.cpl") != std::wstring::npos)
        return g_scene.sansApi ? nullptr : reinterpret_cast<HMODULE>(const_cast<int*>(&kBt));
    if (p.find(L"combase.dll") != std::wstring::npos) return g_scene.sansCombase ? nullptr : reinterpret_cast<HMODULE>(const_cast<int*>(&kCombase));
    faute("LoadLibraryW inattendu");
    return nullptr;
}

FARPROC GetProcAddress(HMODULE module, LPCSTR name)
{
    const std::string n = name;
    if (module == reinterpret_cast<HMODULE>(const_cast<int*>(&kBt))) {
        if (n == "BluetoothFindFirstRadio") return fonction(fauxFindFirstRadio);
        if (n == "BluetoothFindNextRadio") return fonction(fauxFindNextRadio);
        if (n == "BluetoothFindRadioClose") return fonction(fauxFindRadioClose);
        if (n == "BluetoothGetRadioInfo") return fonction(fauxRadioInfo);
        if (n == "BluetoothFindFirstDevice") return fonction(fauxFindFirstDevice);
        if (n == "BluetoothFindNextDevice") return fonction(fauxFindNextDevice);
        if (n == "BluetoothFindDeviceClose") return fonction(fauxFindDeviceClose);
    }
    if (module == reinterpret_cast<HMODULE>(const_cast<int*>(&kCombase))) {
        if (n == "RoInitialize") return fonction(fauxRoInitialize);
        if (n == "RoUninitialize") return fonction(fauxRoUninitialize);
        if (n == "RoActivateInstance") return fonction(fauxActivate);
        if (n == "WindowsCreateString") return fonction(fauxCreateString);
        if (n == "WindowsDeleteString") return fonction(fauxDeleteString);
        if (n == "RoGetActivationFactory") return fonction(fauxGetFactory);
        if (n == "WindowsGetStringRawBuffer") return fonction(fauxStringBuffer);
    }
    faute("GetProcAddress inattendu : " + n);
    return nullptr;
}

DWORD GetLastError() { return g_derniere; }

BOOL CloseHandle(HANDLE h)
{
    Poignee* p = poignee(h, "", "CloseHandle");
    if (!p) return FALSE;
    if (p->genre == "recherche-radio" || p->genre == "recherche-appareil") faute("CloseHandle sur une recherche (il faut BluetoothFind…Close)");
    if (p->genre == "fil" && p->fil.joinable()) {
        std::unique_lock<std::mutex> lock(p->m);
        if (p->fini) {
            lock.unlock();
            p->fil.join();
        }
    }
    p->ouverte = false;
    return TRUE;
}

HANDLE CreateEventW(LPSECURITY_ATTRIBUTES, BOOL manuel, BOOL initial, LPCWSTR)
{
    void* h = nouvellePoignee("événement");
    Poignee* p = poignee(h, "événement", "CreateEventW");
    p->manuel = manuel != 0;
    p->signale = initial != 0;
    return h;
}

BOOL SetEvent(HANDLE h)
{
    Poignee* p = poignee(h, "événement", "SetEvent");
    if (!p) return FALSE;
    {
        std::lock_guard<std::mutex> lock(p->m);
        p->signale = true;
    }
    p->cv.notify_all();
    return TRUE;
}

DWORD WaitForSingleObject(HANDLE h, DWORD ms)
{
    Poignee* p = poignee(h, "", "WaitForSingleObject");
    if (!p) return 0xFFFFFFFF;
    std::unique_lock<std::mutex> lock(p->m);
    const auto fin = std::chrono::steady_clock::now() + std::chrono::milliseconds(ms);
    const bool ok = p->cv.wait_until(lock, fin, [p] { return p->genre == "fil" ? p->fini : p->signale; });
    if (ok && p->genre == "événement" && !p->manuel) p->signale = false;
    return ok ? WAIT_OBJECT_0 : WAIT_TIMEOUT;
}

HANDLE CreateThread(LPSECURITY_ATTRIBUTES, std::size_t, LPTHREAD_START_ROUTINE f, LPVOID arg, DWORD, LPDWORD)
{
    void* h = nouvellePoignee("fil");
    Poignee* p = poignee(h, "fil", "CreateThread");
    p->fil = std::thread([p, f, arg] {
        f(arg);
        {
            std::lock_guard<std::mutex> lock(p->m);
            p->fini = true;
        }
        p->cv.notify_all();
        {
            std::lock_guard<std::mutex> lock(g_rim);
            if (g_ro[std::this_thread::get_id()] != 0) faute("le fil de l'écoute finit sans RoUninitialize");
            g_ro.erase(std::this_thread::get_id());
        }
    });
    return h;
}

void Sleep(DWORD ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }

std::mutex g_secm;
std::map<CRITICAL_SECTION*, std::unique_ptr<std::recursive_mutex>> g_sections;

void InitializeCriticalSection(CRITICAL_SECTION* s)
{
    std::lock_guard<std::mutex> lock(g_secm);
    g_sections[s] = std::make_unique<std::recursive_mutex>();
}
// Une section détruite (ou jamais créée) : une faute, et rien de verrouillé ; ce qui suit touche sans doute de la
// mémoire rendue, qu'ASan voit.
std::recursive_mutex* section(CRITICAL_SECTION* s, const char* qui)
{
    std::lock_guard<std::mutex> lock(g_secm);
    auto it = g_sections.find(s);
    if (it != g_sections.end()) return it->second.get();
    faute(std::string(qui) + " d'une section détruite ou inconnue");
    return nullptr;
}
void EnterCriticalSection(CRITICAL_SECTION* s)
{
    if (std::recursive_mutex* m = section(s, "EnterCriticalSection")) m->lock();
}
void LeaveCriticalSection(CRITICAL_SECTION* s)
{
    if (std::recursive_mutex* m = section(s, "LeaveCriticalSection")) m->unlock();
}
void DeleteCriticalSection(CRITICAL_SECTION* s)
{
    std::lock_guard<std::mutex> lock(g_secm);
    if (!g_sections.erase(s)) faute("DeleteCriticalSection d'une section inconnue");
}

int main(int argc, char** argv)
{
    const std::string partie = argc > 1 ? argv[1] : "tout";
    const bool tout = partie == "tout";
    if (partie == "adaptateurs" || tout) essaie("adaptateurs", partieAdaptateurs);
    if (partie == "recherche" || tout) essaie("recherche", partieRecherche);
    if (partie == "mesure" || tout) essaie("mesure", partieMesure);
    if (partie == "annonces" || tout) essaie("annonces", partieAnnonces);
    if (partie == "refus" || tout) essaie("refus", partieRefus);
    if (partie == "tardive" || tout) essaie("tardive", partieTardive);
    if (partie == "durees" || tout) essaie("durées", partieDurees);
    if (partie == "gatt" || tout) essaie("gatt", partieGatt);
    if (partie == "gatt_nom" || tout) essaie("gatt par nom", partieGattNom);
    if (partie == "gatt_refus" || tout) essaie("gatt refus", partieGattRefus);
    if (partie == "gatt_perte" || tout) essaie("gatt perte", partieGattPerte);
    if (partie == "gatt_tardive" || tout) essaie("gatt tardive", partieGattTardive);
    if (partie == "gatt_hasard") {
        const int tirages = argc > 2 ? std::atoi(argv[2]) : 100;
        const unsigned graine = argc > 3 ? static_cast<unsigned>(std::strtoul(argv[3], nullptr, 10)) : 1u;
        essaie("gatt au hasard", [=] { partieGattHasard(tirages, graine); });
    }
    if (partie == "sansapi") essaie("sans BluetoothApis", partieSansApi);
    if (partie == "sanscombase") essaie("sans combase", partieSansCombase);
    std::printf("%d vérifications%s\n", g_checks, g_echec ? ", des échecs" : "");
    return g_echec ? 1 : 0;
}
