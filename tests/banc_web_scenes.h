// banc_web_scenes.h — ce qu'un client web (web_transport.h) doit savoir faire, contre le serveur d'essai
// (tests/serveur_web.py). Les mêmes scènes pour les deux écritures du transport : libcurl, exécutée pour de
// vrai (banc_web.cpp), et WinHTTP, exécutée contre un faux Windows (banc_web_windows.cpp).
//
// Qui inclut ce fichier a déjà inclus web_transport.h (ou web_transport.cpp), et les en-têtes standard.
#pragma once

static std::atomic<int> g_checks{0};
#define VERIFIE(c)                                                         \
    do {                                                                   \
        ++g_checks;                                                        \
        if (!(c)) {                                                        \
            std::printf("échec ligne %d : %s\n", __LINE__, #c);            \
            scene_echec();                                                 \
            std::fflush(stdout);                                           \
            std::_Exit(1);                                                 \
        }                                                                  \
    } while (0)

// Ce que le banc ajoute au message d'un échec (les fautes que le faux Windows a comptées).
static void scene_echec();

namespace scenes {

using fl::web::Failure;
using Kind = fl::web::Failure::Kind;

// Ce que le moteur sait faire de plus que le strict nécessaire, ou ce que le banc ne peut pas lui montrer.
struct Moteur {
    bool tls = false;           // un vrai serveur HTTPS est là (base_https)
    bool connexions = false;    // les connexions restées ouvertes se voient (le serveur les compte)
    bool compression = false;   // les réponses compressées sont décompressées
    int lenteur = 1500;         // le temps que peut prendre l'abandon d'un échange où rien ne se passe (ms)
    bool attente = true;        // une attente muette s'abandonne en cours de route ; sinon, quand le serveur répond
};

static bool contient(const std::string& s, const std::string& what) { return s.find(what) != std::string::npos; }

static double depuis(std::chrono::steady_clock::time_point t0)
{
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
}

static std::string motif(std::size_t n)
{
    std::string s(n, '\0');
    for (std::size_t i = 0; i < n; ++i) s[i] = static_cast<char>(i % 251);
    return s;
}

// Qui reçoit : il garde tout, et peut abandonner à chaque étape.
struct Recueil : fl::web::Handler {
    fl::web::Response tete;
    std::string corps;
    int tetes = 0;
    bool ordre = true;                        // la tête est venue avant le corps
    bool refuse_tete = false;
    std::size_t refuse_apres = static_cast<std::size_t>(-1);
    std::atomic<bool> arret{false};
    bool leve = false;
    int appels = 0;

    bool head(const fl::web::Response& r) override
    {
        tete = r;
        ++tetes;
        if (!corps.empty()) ordre = false;
        return !refuse_tete;
    }
    bool body(const char* data, std::size_t size) override
    {
        if (tetes != 1) ordre = false;
        if (leve) throw std::runtime_error("le disque est plein");
        corps.append(data, size);
        return corps.size() <= refuse_apres;
    }
    bool proceed() override
    {
        ++appels;
        return !arret.load();
    }
    std::string entete(const std::string& nom) const
    {
        for (const auto& h : tete.headers) {
            std::string a = h.first, b = nom;
            for (char& c : a) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
            for (char& c : b) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
            if (a == b) return h.second;
        }
        return "(absent)";
    }
};

// Un corps de requête : en mémoire d'un seul tenant, ou lu à mesure comme un fichier.
struct Corps : fl::web::Body {
    std::string contenu;
    std::size_t lu = 0;
    bool tenant = true;        // se donne d'un seul tenant (data)
    bool relisible = true;
    std::size_t annonce = static_cast<std::size_t>(-1);   // la taille dite, si elle n'est pas la vraie
    int retours = 0;

    explicit Corps(std::string c, bool d = true) : contenu(std::move(c)), tenant(d) {}
    std::uint64_t size() const override { return annonce == static_cast<std::size_t>(-1) ? contenu.size() : annonce; }
    std::size_t read(char* data, std::size_t size) override
    {
        const std::size_t n = std::min(size, contenu.size() - lu);
        std::memcpy(data, contenu.data() + lu, n);
        lu += n;
        return n;
    }
    bool rewind() override
    {
        ++retours;
        lu = 0;
        return relisible;
    }
    const char* data() const override { return tenant ? contenu.data() : nullptr; }
};

// La valeur d'une clé dans le JSON que rend /echo : assez pour ce banc (une chaîne, ou un nombre).
static std::string valeur(const std::string& json, const std::string& cle)
{
    const std::string marque = "\"" + cle + "\": ";
    const std::size_t at = json.find(marque);
    if (at == std::string::npos) return "(absent)";
    std::size_t k = at + marque.size();
    if (json[k] != '"') return json.substr(k, json.find_first_of(",}", k) - k);
    std::string out;
    for (++k; k < json.size() && json[k] != '"'; ++k) {
        if (json[k] == '\\' && k + 1 < json.size()) ++k;
        out += json[k];
    }
    return out;
}

struct Issue {
    bool echec = false;
    Kind genre = Kind::Other;
    std::string message;
    std::string autre;   // une exception qui n'est pas un échec du transport
};

static Issue fais(fl::web::Client& client, const fl::web::Request& r, Recueil& recueil)
{
    Issue issue;
    try {
        const fl::web::Response fin = client.perform(r, recueil);
        // La réponse rendue est celle que la tête a montrée, son adresse en plus.
        if (fin.status != recueil.tete.status || fin.headers.size() != recueil.tete.headers.size()) issue.autre = "réponse rendue différente de la tête";
        recueil.tete.url = fin.url;
    } catch (const Failure& e) {
        issue.echec = true;
        issue.genre = e.kind;
        issue.message = e.what();
    } catch (const std::exception& e) {
        issue.autre = e.what();
    }
    return issue;
}

static fl::web::Request vers(const std::string& url, const std::string& methode = "GET")
{
    fl::web::Request r;
    r.url = url;
    r.method = methode;
    r.totalMs = 20000;
    return r;
}

static void toutes(const std::string& base, const std::string& base_https, const Moteur& moteur)
{
    fl::web::ClientSettings reglages;
    reglages.agent = "Filaire-banc/0.36";
    const std::unique_ptr<fl::web::Client> client = fl::web::openClient(reglages);
    VERIFIE(!client->engine().empty());

    {   // Une lecture : le statut, sa raison, les en-têtes, le corps, l'adresse.
        Recueil r;
        const Issue i = fais(*client, vers(base + "/texte"), r);
        VERIFIE(!i.echec && i.autre.empty());
        VERIFIE(r.tete.status == 200 && r.tete.reason == "OK" && r.tetes == 1 && r.ordre);
        VERIFIE(r.corps == "bonjour, été comme hiver\n");
        VERIFIE(contient(r.entete("content-type"), "text/plain") && r.entete("Content-Length") == "27");
        VERIFIE(r.tete.url == base + "/texte" && r.appels >= 1);
        Recueil j;
        VERIFIE(!fais(*client, vers(base + "/json"), j).echec && contient(j.corps, "\"mesure\": 12.5") && j.entete("content-type") == "application/json");
    }
    {   // Ce qui part : la méthode, les en-têtes donnés, celui du client, le corps et sa taille.
        Recueil r;
        fl::web::Request q = vers(base + "/echo?a=1&b=deux%20mots", "POST");
        Corps corps("{\"consigne\": 3.3, \"voie\": \"A\"}");
        q.body = &corps;
        q.headers = {{"Content-Type", "application/json"}, {"X-Essai", "valeur avec espaces"}, {"Accept", "application/json"}};
        VERIFIE(!fais(*client, q, r).echec && r.tete.status == 200);
        VERIFIE(valeur(r.corps, "methode") == "POST" && valeur(r.corps, "chemin") == "/echo" && valeur(r.corps, "question") == "a=1&b=deux%20mots");
        VERIFIE(valeur(r.corps, "corps") == "{\"consigne\": 3.3, \"voie\": \"A\"}" && valeur(r.corps, "taille") == "30");
        VERIFIE(valeur(r.corps, "content-type") == "application/json" && valeur(r.corps, "content-length") == "30");
        VERIFIE(valeur(r.corps, "x-essai") == "valeur avec espaces" && valeur(r.corps, "accept") == "application/json");
        VERIFIE(valeur(r.corps, "user-agent") == "Filaire-banc/0.36" && valeur(r.corps, "expect") == "(absent)");
        VERIFIE(contient(valeur(r.corps, "host"), "127.0.0.1:"));
        // L'en-tête User-Agent d'une requête l'emporte sur celui du client.
        Recueil s;
        fl::web::Request u = vers(base + "/echo");
        u.headers = {{"User-Agent", "autre/1.0"}};
        VERIFIE(!fais(*client, u, s).echec && valeur(s.corps, "user-agent") == "autre/1.0" && valeur(s.corps, "methode") == "GET");
    }
    {   // Les autres méthodes, avec ou sans corps ; un corps vide.
        for (const char* methode : {"PUT", "PATCH", "DELETE"}) {
            Recueil r;
            fl::web::Request q = vers(base + "/echo", methode);
            Corps corps(std::string("corps de ") + methode);
            q.body = &corps;
            q.headers = {{"Content-Type", "text/plain"}};
            VERIFIE(!fais(*client, q, r).echec && valeur(r.corps, "methode") == methode && valeur(r.corps, "corps") == std::string("corps de ") + methode);
        }
        for (const char* methode : {"DELETE", "OPTIONS"}) {
            Recueil r;
            VERIFIE(!fais(*client, vers(base + "/echo", methode), r).echec && valeur(r.corps, "methode") == methode && valeur(r.corps, "taille") == "0");
        }
        Recueil r;
        fl::web::Request q = vers(base + "/echo", "POST");
        Corps vide("");
        q.body = &vide;
        VERIFIE(!fais(*client, q, r).echec && valeur(r.corps, "methode") == "POST" && valeur(r.corps, "content-length") == "0");
        // HEAD : la tête, sans corps.
        Recueil t;
        VERIFIE(!fais(*client, vers(base + "/texte", "HEAD"), t).echec && t.tete.status == 200 && t.corps.empty() && t.tetes == 1);
        VERIFIE(t.entete("content-length") == "27");
    }
    {   // Un statut 4xx ou 5xx est une réponse, pas un échec ; une réponse sans corps ; des en-têtes en double.
        Recueil r;
        VERIFIE(!fais(*client, vers(base + "/statut/404?motif=pas%20ici"), r).echec && r.tete.status == 404 && r.tete.reason == "Not Found");
        VERIFIE(r.corps == "statut 404 : pas ici");
        Recueil s;
        VERIFIE(!fais(*client, vers(base + "/statut/503"), s).echec && s.tete.status == 503 && contient(s.corps, "statut 503"));
        Recueil t;
        VERIFIE(!fais(*client, vers(base + "/statut/204"), t).echec && t.tete.status == 204 && t.corps.empty() && t.tetes == 1);
        Recueil d;
        VERIFIE(!fais(*client, vers(base + "/doubles"), d).echec);
        std::string doubles;
        for (const auto& h : d.tete.headers)
            if (h.first == "X-Double") doubles += h.second;
        VERIFIE(doubles == "ab" && d.entete("x-vide").empty());
    }
    {   // Les redirections : suivies, ou non ; trop nombreuses ; la méthode et le corps après elles.
        Recueil r;
        VERIFIE(!fais(*client, vers(base + "/redirige/3"), r).echec && r.tete.status == 200 && r.corps == "arrivé" && r.tetes == 1);
        VERIFIE(r.tete.url == base + "/redirige/0" && r.entete("location") == "(absent)");
        Recueil s;
        fl::web::Request q = vers(base + "/redirige/3");
        q.follow = false;
        VERIFIE(!fais(*client, q, s).echec && s.tete.status == 302 && s.entete("Location") == "/redirige/2" && s.corps == "par ici");
        Recueil t;
        q.follow = true;
        q.maxRedirects = 2;
        const Issue trop = fais(*client, q, t);
        VERIFIE(trop.echec && trop.genre == Kind::Redirects && contient(trop.message, "redirection impossible : plus de 2 à la suite"));
        Recueil b;
        const Issue boucle = fais(*client, vers(base + "/boucle"), b);
        VERIFIE(boucle.echec && boucle.genre == Kind::Redirects && b.corps.empty());
        // Un POST redirigé par 302 devient un GET, sans corps ; par 307, il est refait tel quel : le corps en
        // mémoire, et le corps lu à mesure, qu'il faut alors relire depuis le début.
        for (const bool tenant : {true, false}) {
            Recueil p;
            fl::web::Request post = vers(base + "/redirige-vers?code=302&vers=/echo", "POST");
            Corps corps("donnée", tenant);
            post.body = &corps;
            post.headers = {{"Content-Type", "text/plain"}};
            VERIFIE(!fais(*client, post, p).echec && valeur(p.corps, "methode") == "GET" && valeur(p.corps, "taille") == "0");
            Recueil g;
            post.url = base + "/redirige-vers?code=307&vers=/echo";
            Corps encore("donnée à refaire", tenant);
            post.body = &encore;
            VERIFIE(!fais(*client, post, g).echec && valeur(g.corps, "methode") == "POST" && valeur(g.corps, "corps") == "donnée à refaire");
            VERIFIE(tenant || encore.retours >= 1);
        }
        // Un corps qui ne se relit pas, et que la redirection redemande.
        Recueil n;
        fl::web::Request post = vers(base + "/redirige-vers?code=307&vers=/echo", "POST");
        Corps perdu("une seule fois", false);
        perdu.relisible = false;
        post.body = &perdu;
        const Issue relu = fais(*client, post, n);
        VERIFIE(relu.echec && relu.genre == Kind::Body && contient(relu.message, "ne se laisse pas relire"));
    }
    {   // Des réponses volumineuses, d'un bloc ou par morceaux ; un envoi volumineux, lu à mesure.
        Recueil r;
        VERIFIE(!fais(*client, vers(base + "/gros?n=3000000"), r).echec && r.corps == motif(3000000) && r.ordre);
        Recueil m;
        VERIFIE(!fais(*client, vers(base + "/morceaux?n=40&taille=5000"), m).echec && m.corps == motif(200000));
        Recueil o;
        VERIFIE(!fais(*client, vers(base + "/octets"), o).echec && o.corps == std::string("\x00\xFF\xFE\x01\x80\x0A\x0D\x00", 8));
        for (const bool tenant : {true, false}) {
            Recueil d;
            fl::web::Request q = vers(base + "/depot-motif", "PUT");
            Corps corps(motif(2500000), tenant);
            q.body = &corps;
            q.headers = {{"Content-Type", "application/octet-stream"}};
            VERIFIE(!fais(*client, q, d).echec && valeur(d.corps, "taille") == "2500000" && valeur(d.corps, "motif") == "true" && valeur(d.corps, "methode") == "PUT");
        }
        if (moteur.compression) {
            Recueil g;
            VERIFIE(!fais(*client, vers(base + "/gzip"), g).echec && contient(g.corps, "texte compressé, ligne 199\n") && g.corps.size() > 4000);
        }
        // Un corps plus court qu'annoncé : dit tout de suite, plutôt qu'un serveur qui attend la suite.
        Recueil c;
        fl::web::Request q = vers(base + "/echo", "POST");
        Corps court("dix octets", false);
        court.annonce = 5000;
        q.body = &court;
        const Issue i = fais(*client, q, c);
        VERIFIE(i.echec && i.genre == Kind::Body && contient(i.message, "plus court qu'annoncé"));
    }
    {   // Les délais : celui de l'échange entier ; sans lui, le temps que le serveur peut rester muet.
        Recueil r;
        fl::web::Request q = vers(base + "/lent?ms=3000");
        q.totalMs = 400;
        auto t0 = std::chrono::steady_clock::now();
        const Issue tard = fais(*client, q, r);
        VERIFIE(tard.echec && tard.genre == Kind::Timeout && contient(tard.message, "dans le délai (0,4 s)") && contient(tard.message, "127.0.0.1:"));
        VERIFIE(depuis(t0) >= 350 && depuis(t0) < 2500 && r.tetes == 0);
        Recueil s;
        q.url = base + "/lent?ms=300";
        q.totalMs = 5000;
        VERIFIE(!fais(*client, q, s).echec && s.corps == "enfin");
        // Le délai passe au milieu du corps : la tête a été vue, puis l'échec.
        Recueil m;
        q.url = base + "/lent-corps?ms=3000&n=20000";
        q.totalMs = 500;
        const Issue milieu = fais(*client, q, m);
        VERIFIE(milieu.echec && milieu.genre == Kind::Timeout && m.tetes == 1 && m.corps.size() <= 20000);
        Recueil u;
        q.url = base + "/muet?ms=6000";
        q.totalMs = -1;
        q.silenceMs = 1000;
        t0 = std::chrono::steady_clock::now();
        const Issue muet = fais(*client, q, u);
        VERIFIE(muet.echec && muet.genre == Kind::Timeout && contient(muet.message, "n'envoie plus rien depuis 1 s"));
        VERIFIE(depuis(t0) >= 900 && depuis(t0) < 4500);
        // Sans limite d'ensemble, une réponse lente mais qui vient est attendue.
        Recueil v;
        q.url = base + "/lent?ms=700";
        q.silenceMs = 5000;
        VERIFIE(!fais(*client, q, v).echec && v.corps == "enfin");
    }
    {   // Les échecs : rien n'écoute, un hôte inconnu, une connexion fermée sans réponse, autre chose que du
        // HTTP, une adresse qui n'en est pas une.
        Recueil r;
        const Issue ferme = fais(*client, vers("http://127.0.0.1:1/x"), r);
        VERIFIE(ferme.echec && ferme.genre == Kind::Connect && contient(ferme.message, "connexion impossible à 127.0.0.1:1 : rien n'y écoute"));
        const Issue inconnu = fais(*client, vers("http://hote.inconnu.invalid/x"), r);
        VERIFIE(inconnu.echec && inconnu.genre == Kind::Resolve && contient(inconnu.message, "hôte introuvable : « hote.inconnu.invalid »"));
        const Issue coupe = fais(*client, vers(base + "/ferme"), r);
        VERIFIE(coupe.echec && coupe.genre == Kind::Protocol);
        const Issue charabia = fais(*client, vers(base + "/n-importe-quoi"), r);
        VERIFIE(charabia.echec && charabia.genre == Kind::Protocol);
        for (const char* adresse : {"ftp://exemple.fr/x", "exemple.fr/x", "http://", "http://:80/x", "http://jean:secret@exemple.fr/", "http://exemple.fr:port/",
                                    "http://exemple.fr:70000/", "http://[::1/x", ""}) {
            const Issue faux = fais(*client, vers(adresse), r);
            VERIFIE(faux.echec && faux.genre == Kind::Address && contient(faux.message, std::string("adresse incorrecte : « ") + adresse + " »"));
        }
        VERIFIE(r.tetes == 0 && r.corps.empty());
        // Les parenthèses de la fin disent ce qu'en dit le système.
        VERIFIE(ferme.message.back() == ')' && contient(ferme.message, " ("));
    }
    {   // Qui reçoit abandonne : à la tête, au milieu du corps, pendant l'attente ; ou lève une exception.
        Recueil r;
        r.refuse_tete = true;
        const Issue tete = fais(*client, vers(base + "/gros?n=500000"), r);
        VERIFIE(tete.echec && tete.genre == Kind::Aborted && r.tetes == 1 && r.corps.empty());
        Recueil s;
        s.refuse_apres = 100000;
        const Issue milieu = fais(*client, vers(base + "/gros?n=3000000"), s);
        VERIFIE(milieu.echec && milieu.genre == Kind::Aborted && s.corps.size() > 100000 && s.corps.size() < 3000000);
        Recueil t;
        t.leve = true;
        const Issue leve = fais(*client, vers(base + "/texte"), t);
        VERIFIE(!leve.echec && leve.autre == "le disque est plein");
        Recueil u;
        std::thread arret([&u] {
            std::this_thread::sleep_for(std::chrono::milliseconds(300));
            u.arret = true;
        });
        const auto t0 = std::chrono::steady_clock::now();
        if (moteur.attente) {
            const Issue attente = fais(*client, vers(base + "/lent?ms=" + std::to_string(moteur.lenteur + 2500)), u);
            VERIFIE(attente.echec && attente.genre == Kind::Aborted && depuis(t0) >= 250 && depuis(t0) < moteur.lenteur + 1200);
        } else {
            // L'attente de la réponse ne s'interrompt pas : l'abandon se fait dès que le serveur répond.
            const Issue attente = fais(*client, vers(base + "/lent?ms=1200"), u);
            VERIFIE(attente.echec && attente.genre == Kind::Aborted && depuis(t0) >= 1100 && depuis(t0) < 3000);
        }
        arret.join();
        VERIFIE(u.tetes == 0 && u.corps.empty());
        Recueil v;
        v.arret = true;   // déjà demandé : la requête ne part même pas
        const std::size_t avant = v.corps.size();
        VERIFIE(fais(*client, vers(base + "/texte"), v).genre == Kind::Aborted && v.corps.size() == avant && v.tetes == 0);
        // Le client sert encore, après tout cela.
        Recueil w;
        VERIFIE(!fais(*client, vers(base + "/texte"), w).echec && w.tete.status == 200);
    }
    {   // Les cookies : gardés d'une requête à l'autre par un client qui les garde, et par lui seul.
        fl::web::ClientSettings avec = reglages;
        avec.cookies = true;
        const std::unique_ptr<fl::web::Client> gardien = fl::web::openClient(avec);
        Recueil r;
        VERIFIE(!fais(*gardien, vers(base + "/cookie/pose?nom=session&valeur=abc123"), r).echec && r.corps == "posé");
        Recueil s;
        VERIFIE(!fais(*gardien, vers(base + "/cookie/lit"), s).echec && s.corps == "session=abc123");
        Recueil t;   // et à travers une redirection
        VERIFIE(!fais(*gardien, vers(base + "/redirige-vers?vers=/cookie/lit"), t).echec && t.corps == "session=abc123");
        Recueil u;
        VERIFIE(!fais(*client, vers(base + "/cookie/pose?nom=session&valeur=xyz"), u).echec);
        Recueil v;
        VERIFIE(!fais(*client, vers(base + "/cookie/lit"), v).echec && v.corps.empty());
        // Deux clients qui gardent les cookies ont chacun les leurs.
        const std::unique_ptr<fl::web::Client> autre = fl::web::openClient(avec);
        Recueil w;
        VERIFIE(!fais(*autre, vers(base + "/cookie/lit"), w).echec && w.corps.empty());
    }
    if (moteur.connexions) {   // Les connexions restent ouvertes d'une requête à l'autre.
        const std::unique_ptr<fl::web::Client> neuf = fl::web::openClient(reglages);
        Recueil avant;
        VERIFIE(!fais(*neuf, vers(base + "/compte"), avant).echec);
        for (int k = 0; k < 6; ++k) {
            Recueil r;
            VERIFIE(!fais(*neuf, vers(base + "/texte"), r).echec);
        }
        Recueil apres;
        VERIFIE(!fais(*neuf, vers(base + "/compte"), apres).echec);
        VERIFIE(std::stoi(valeur(apres.corps, "requetes")) == std::stoi(valeur(avant.corps, "requetes")) + 7);
        VERIFIE(std::stoi(valeur(apres.corps, "connexions")) == std::stoi(valeur(avant.corps, "connexions")));
    }
    {   // Plusieurs fils d'exécution sur le même client, avec ou sans cookies.
        for (const bool cookies : {false, true}) {
            fl::web::ClientSettings c = reglages;
            c.cookies = cookies;
            const std::unique_ptr<fl::web::Client> commun = fl::web::openClient(c);
            std::atomic<int> bons{0};
            std::vector<std::thread> fils;
            for (int f = 0; f < 4; ++f)
                fils.emplace_back([&, f] {
                    for (int k = 0; k < 8; ++k) {
                        Recueil r;
                        fl::web::Request q = vers(base + "/echo?fil=" + std::to_string(f) + "&tour=" + std::to_string(k), "POST");
                        Corps corps("fil " + std::to_string(f) + " tour " + std::to_string(k), k % 2 == 0);
                        q.body = &corps;
                        q.headers = {{"Content-Type", "text/plain"}};
                        if (!fais(*commun, q, r).echec && valeur(r.corps, "corps") == corps.contenu &&
                            valeur(r.corps, "question") == "fil=" + std::to_string(f) + "&tour=" + std::to_string(k))
                            ++bons;
                    }
                });
            for (std::thread& t : fils) t.join();
            VERIFIE(bons.load() == 32);
        }
    }
    if (moteur.tls) {   // Un vrai serveur HTTPS, au certificat auto-signé : refusé, sauf si l'on ne vérifie pas.
        Recueil r;
        const Issue refuse = fais(*client, vers(base_https + "/texte"), r);
        VERIFIE(refuse.echec && refuse.genre == Kind::Certificate && contient(refuse.message, "le certificat de 127.0.0.1:") && r.tetes == 0);
        Recueil s;
        fl::web::Request q = vers(base_https + "/texte");
        q.verify = false;
        VERIFIE(!fais(*client, q, s).echec && s.tete.status == 200 && s.corps == "bonjour, été comme hiver\n");
        // Un POST chiffré, et un port qui ne parle pas HTTPS.
        Recueil t;
        q = vers(base_https + "/echo", "POST");
        q.verify = false;
        Corps corps("chiffré");
        q.body = &corps;
        VERIFIE(!fais(*client, q, t).echec && valeur(t.corps, "corps") == "chiffré");
        Recueil u;
        std::string clair = base;
        clair.replace(0, 4, "https");
        q = vers(clair + "/texte");
        q.totalMs = 3000;
        const Issue pas_tls = fais(*client, q, u);
        VERIFIE(pas_tls.echec && (pas_tls.genre == Kind::Secure || pas_tls.genre == Kind::Protocol || pas_tls.genre == Kind::Timeout));
    }
    std::puts("scènes : ok");
}

// Les morceaux d'une adresse, et les lignes d'en-tête : les deux fonctions que le transport partage.
static void outils()
{
    fl::web::Address a;
    VERIFIE(fl::web::splitAddress("https://exemple.fr:8443/a/b?x=1#ancre", a) && a.secure && a.host == "exemple.fr" && a.port == 8443 && a.target == "/a/b?x=1");
    VERIFIE(fl::web::splitAddress("HTTP://Exemple.FR", a) && !a.secure && a.host == "Exemple.FR" && a.port == 80 && a.target == "/");
    VERIFIE(fl::web::splitAddress("https://exemple.fr?x=1", a) && a.port == 443 && a.target == "/?x=1");
    VERIFIE(fl::web::splitAddress("http://[::1]:8080/x", a) && a.host == "[::1]" && a.port == 8080 && a.target == "/x");
    VERIFIE(fl::web::splitAddress("http://[fe80::1]", a) && a.host == "[fe80::1]" && a.port == 80);
    VERIFIE(fl::web::splitAddress("http://192.168.1.20:5000", a) && a.host == "192.168.1.20" && a.port == 5000);
    VERIFIE(fl::web::splitAddress("http://exemple.fr:/x", a) && a.port == 80);
    for (const char* faux : {"", "exemple.fr", "ftp://exemple.fr", "http://", "http:///x", "http://a@b/", "http://exemple.fr:0/", "http://exemple.fr:65536/",
                             "http://exemple.fr:8o/", "http://[::1", "http://[::1]x/", "http://[]/", "https:/exemple.fr"})
        VERIFIE(!fl::web::splitAddress(faux, a));
    fl::web::Response r;
    fl::web::addHeaderLine(r, "HTTP/1.1 302 Found\r\n");
    fl::web::addHeaderLine(r, "Location: /ailleurs\r\n");
    VERIFIE(r.status == 302 && r.reason == "Found" && r.headers.size() == 1);
    fl::web::addHeaderLine(r, "\r\n");
    fl::web::addHeaderLine(r, "HTTP/2 200 \r\n");
    VERIFIE(r.status == 200 && r.reason.empty() && r.headers.empty());
    fl::web::addHeaderLine(r, "Content-Type:   text/html; charset=utf-8  \r\n");
    fl::web::addHeaderLine(r, "X-Vide:\r\n");
    fl::web::addHeaderLine(r, "pas un en-tête\r\n");
    fl::web::addHeaderLine(r, ": sans nom\r\n");
    VERIFIE(r.headers.size() == 2 && r.headers[0].first == "Content-Type" && r.headers[0].second == "text/html; charset=utf-8" && r.headers[1].second.empty());
    fl::web::addHeaderLine(r, "HTTP/1.1 404 Not Found");
    VERIFIE(r.status == 404 && r.reason == "Not Found" && r.headers.empty());
    std::puts("outils : ok");
}

}  // namespace scenes
