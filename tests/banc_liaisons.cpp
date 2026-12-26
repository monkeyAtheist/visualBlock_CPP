// banc_liaisons.cpp — les liaisons (fl_link.h, link_transport.cpp) contre le système lui-même : TCP et
// UDP sur l'interface locale, pipes nommés, programmes lancés, port série par un pseudo-terminal. Linux
// et macOS ; la branche Windows a son banc, contre des doublures.
//
//   g++ -std=c++17 -pthread -I resources tests/banc_liaisons.cpp resources/link_transport.cpp -o banc && ./banc
#define FLRT_TASKS
#include "fl_link.h"

#include <cstdio>
#include <fcntl.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <termios.h>
#include <unistd.h>

using namespace flrt;

static std::atomic<int> g_checks{0};
#define VERIFIE(c)                                                         \
    do {                                                                   \
        ++g_checks;                                                        \
        if (!(c)) {                                                        \
            std::printf("échec ligne %d : %s\n", __LINE__, #c);            \
            std::fflush(stdout);                                           \
            std::_Exit(1);                                                 \
        }                                                                  \
    } while (0)

static const char* const ICI = "banc";

// Le message de l'erreur que lève f, « (rien) » si elle n'en lève pas ; code reçoit son code.
template <typename F>
static std::string echoue(F f, int32_t* code = nullptr)
{
    try {
        f();
    } catch (const Error& e) {
        if (code) *code = e.code;
        return e.message;
    }
    return "(rien)";
}

static bool contient(const std::string& s, const std::string& what) { return s.find(what) != std::string::npos; }

static double depuis(std::chrono::steady_clock::time_point t0)
{
    return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
}

// --- TCP -------------------------------------------------------------------------------------------

static void tcp()
{
    int32_t port = 0;
    const Listener ecoute = link_tcp_listen(0, "127.0.0.1", port, ICI);
    VERIFIE(port > 0 && link_listener_is_open(ecoute));
    VERIFIE(to_string(ecoute) == "écoute ouverte (le port " + std::to_string(port) + ")");

    // Personne ne vient : le délai passe.
    Link client, serveur;
    auto t0 = std::chrono::steady_clock::now();
    VERIFIE(link_accept(ecoute, 60, serveur, ICI));
    VERIFIE(depuis(t0) >= 55 && depuis(t0) < 400);
    VERIFIE(!link_is_open(serveur) && to_string(serveur) == "liaison fermée");

    client = link_tcp_connect("127.0.0.1", port, 2000, ICI);
    VERIFIE(!link_accept(ecoute, 2000, serveur, ICI));
    VERIFIE(link_is_open(client) && link_is_open(serveur));
    std::string nom, nature, ici, labas;
    link_info(client, nom, nature, ici, labas, ICI);
    VERIFIE(nom == "127.0.0.1:" + std::to_string(port) && nature == "connexion TCP");
    VERIFIE(labas == "127.0.0.1:" + std::to_string(port) && contient(ici, "127.0.0.1:"));
    std::string nom2, nature2, ici2, labas2;
    link_info(serveur, nom2, nature2, ici2, labas2, ICI);
    VERIFIE(labas2 == ici && ici2 == labas && nom2 == ici);
    VERIFIE(to_string(client) == "liaison ouverte (" + nom + ")");

    // Lignes, dans les deux sens ; une fin de ligne LF lit aussi CRLF.
    std::string texte;
    bool fermee = true;
    VERIFIE(!link_write_line(client, "bonjour", "lf", -1, ICI));
    VERIFIE(!link_read_line(serveur, "lf", 2000, texte, fermee, ICI) && texte == "bonjour" && !fermee);
    VERIFIE(!link_write(serveur, "un\r\ndeux\ntrois", -1, ICI));
    VERIFIE(!link_read_line(client, "lf", 2000, texte, fermee, ICI) && texte == "un");
    VERIFIE(!link_read_line(client, "lf", 2000, texte, fermee, ICI) && texte == "deux");
    // « trois » n'a pas sa fin de ligne : le délai passe, et rien n'est perdu.
    t0 = std::chrono::steady_clock::now();
    VERIFIE(link_read_line(client, "lf", 80, texte, fermee, ICI) && texte.empty() && !fermee);
    VERIFIE(depuis(t0) >= 75 && depuis(t0) < 500);
    VERIFIE(link_pending(client, ICI) == 5);
    VERIFIE(!link_write(serveur, "\n", -1, ICI));
    VERIFIE(!link_read_line(client, "lf", 2000, texte, fermee, ICI) && texte == "trois");
    VERIFIE(link_pending(client, ICI) == 0);
    // Sans attendre : rien n'est là.
    VERIFIE(link_read(client, 100, 0, texte, fermee, ICI) && texte.empty() && !fermee);

    // CRLF strict, CR, une fin de ligne quelconque.
    VERIFIE(!link_write(serveur, "a\nb\r\nc\rd;;e", -1, ICI));
    VERIFIE(!link_read_line(client, "crlf", 2000, texte, fermee, ICI) && texte == "a\nb");
    VERIFIE(!link_read_line(client, "cr", 2000, texte, fermee, ICI) && texte == "c");
    VERIFIE(!link_read_line(client, ";;", 2000, texte, fermee, ICI) && texte == "d");
    VERIFIE(echoue([&] { link_read_line(client, "", 0, texte, fermee, ICI); }) == "la fin de ligne est vide");

    // Un nombre d'octets ; jusqu'à une marque, gardée ou non ; ce qui vient comme il vient.
    VERIFIE(!link_write(serveur, "0123456789", -1, ICI));
    VERIFIE(!link_read_exact(client, 1, 2000, texte, fermee, ICI) && texte == "e");
    VERIFIE(!link_read_exact(client, 4, 2000, texte, fermee, ICI) && texte == "0123");
    VERIFIE(link_read_exact(client, 100, 50, texte, fermee, ICI) && texte.empty());   // il n'y en a que 6
    VERIFIE(!link_read_until(client, "78", false, 2000, texte, fermee, ICI) && texte == "456");
    VERIFIE(!link_write(serveur, "<fin>suite", -1, ICI));
    VERIFIE(!link_read_until(client, "<fin>", true, 2000, texte, fermee, ICI) && texte == "9<fin>");
    VERIFIE(!link_read(client, 3, 2000, texte, fermee, ICI) && texte == "sui");
    VERIFIE(!link_read(client, 100, 2000, texte, fermee, ICI) && texte == "te");
    int32_t code = 0;
    VERIFIE(contient(echoue([&] { link_read(client, 0, 0, texte, fermee, ICI); }, &code), "« au plus » vaut 0") && code == kBadValue);
    VERIFIE(contient(echoue([&] { link_read_exact(client, 0, 0, texte, fermee, ICI); }), "« nombre » vaut 0"));
    VERIFIE(echoue([&] { link_read_until(client, "", false, 0, texte, fermee, ICI); }) == "la marque est vide");

    // Une marque à cheval sur deux arrivées.
    VERIFIE(!link_write(serveur, "abc<f", -1, ICI));
    VERIFIE(link_read_until(client, "<fin>", false, 60, texte, fermee, ICI));
    VERIFIE(!link_write(serveur, "in>def", -1, ICI));
    VERIFIE(!link_read_until(client, "<fin>", false, 2000, texte, fermee, ICI) && texte == "abc");
    // Changer de marque reprend la recherche au début.
    VERIFIE(link_read_until(client, "zz", false, 40, texte, fermee, ICI));
    VERIFIE(!link_read_until(client, "e", false, 2000, texte, fermee, ICI) && texte == "d");
    link_discard(client, ICI);
    VERIFIE(link_pending(client, ICI) == 0);

    // Des octets quelconques, zéro compris ; un gros envoi, plus gros que les tampons du système.
    const std::string octets("\x00\x01\xff\x00\x7f", 5);
    VERIFIE(!link_write(client, octets, -1, ICI));
    VERIFIE(!link_read_exact(serveur, 5, 2000, texte, fermee, ICI) && texte == octets);
    std::string gros(3 * 1024 * 1024, 'x');
    for (std::size_t k = 0; k < gros.size(); ++k) gros[k] = static_cast<char>('a' + k % 23);
    {
        std::string recu;
        Task lecteur("la tâche « lecteur »", [&] {
            std::string morceau;
            bool fin = false;
            while (recu.size() < gros.size() && !link_read(serveur, 65536, 5000, morceau, fin, ICI) && !fin) recu += morceau;
        });
        VERIFIE(!link_write(client, gros, 10000, ICI));
        lecteur.join();
        VERIFIE(recu == gros);
    }
    // Personne ne lit : l'écriture attend, puis son délai passe ; ce qui est parti reste dans l'ordre.
    t0 = std::chrono::steady_clock::now();
    VERIFIE(link_write(client, gros + gros + gros + gros, 150, ICI));
    VERIFIE(depuis(t0) >= 140 && depuis(t0) < 1500);

    // « Demander » : la question, puis la ligne de la réponse.
    {
        const Link c2 = link_tcp_connect("localhost", port, 2000, ICI);
        Link s2;
        VERIFIE(!link_accept(ecoute, 2000, s2, ICI));
        Task repondeur("la tâche « répondeur »", [&] {
            std::string question;
            bool fin = false;
            while (!link_read_line(s2, "lf", 5000, question, fin, ICI) && !fin) link_write_line(s2, "re:" + question, "crlf", -1, ICI);
        });
        std::string reponse;
        VERIFIE(!link_query(c2, "ping", "lf", 3000, reponse, fermee, ICI) && reponse == "re:ping" && !fermee);
        VERIFIE(!link_query(c2, "*IDN?", "lf", 3000, reponse, fermee, ICI) && reponse == "re:*IDN?");
        // L'émission finie, le serveur lit la fin ; la réception reste ouverte.
        VERIFIE(!link_finish(c2, 1000, ICI));
        repondeur.join();
        VERIFIE(!link_finish(c2, 1000, ICI));   // une seconde fois : rien
        VERIFIE(contient(echoue([&] { link_write(c2, "x", -1, ICI); }, &code), "l'émission est finie : on n'y écrit plus") && code == kLinkError);
        VERIFIE(link_is_open(c2));
        VERIFIE(!link_write(s2, "encore\n", -1, ICI));
        VERIFIE(!link_read_line(c2, "lf", 2000, reponse, fermee, ICI) && reponse == "encore");
        // Le serveur ferme : ce qui était arrivé se lit encore, même sans fin de ligne, puis « fermée ? ».
        VERIFIE(!link_write(s2, "reste", -1, ICI));
        link_close(s2);
        VERIFIE(!link_is_open(s2) && to_string(s2) == "liaison fermée (" + s2.state->name + ")");
        VERIFIE(!link_read_line(c2, "lf", 2000, reponse, fermee, ICI) && reponse == "reste" && !fermee);
        VERIFIE(!link_read_line(c2, "lf", 2000, reponse, fermee, ICI) && reponse.empty() && fermee);
        VERIFIE(!link_read(c2, 10, -1, reponse, fermee, ICI) && fermee);
        VERIFIE(contient(echoue([&] { link_query(c2, "?", "lf", 0, reponse, fermee, ICI); }), "l'émission est finie"));
        VERIFIE(link_pending(c2, ICI) == 0);
        // Une liaison fermée par le programme : s'en servir est une erreur.
        const std::string m = echoue([&] { link_write(s2, "x", -1, ICI); }, &code);
        VERIFIE(m == "liaison (" + s2.state->name + ") : fermée" && code == kLinkError);
        VERIFIE(contient(echoue([&] { link_read(s2, 1, 0, reponse, fermee, ICI); }), " : fermée"));
        link_close(s2);   // fermer deux fois ne fait rien
    }
    // Écrire à qui a fermé : la liaison est rompue, et se ferme.
    {
        const Link c3 = link_tcp_connect("127.0.0.1", port, 2000, ICI);
        Link s3;
        VERIFIE(!link_accept(ecoute, 2000, s3, ICI));
        link_close(s3);
        std::string m;
        for (int k = 0; k < 50 && m.empty(); ++k) {
            m = echoue([&] { link_write(c3, std::string(4096, 'z'), 1000, ICI); }, &code);
            if (m == "(rien)") m.clear(), wait_ms(10);
        }
        VERIFIE(contient(m, "l'autre bout a fermé") && contient(m, " ; la liaison est fermée") && code == kLinkError);
        VERIFIE(!link_is_open(c3));
        VERIFIE(contient(echoue([&] { link_write(c3, "x", -1, ICI); }), " : fermée (l'autre bout a fermé"));
        VERIFIE(c3.state->resource == nullptr);   // rendue au système aussitôt
    }

    // Une liaison jamais ouverte ; les refus de la connexion.
    const Link jamais;
    VERIFIE(contient(echoue([&] { link_write(jamais, "x", -1, ICI); }, &code), "liaison jamais ouverte") && code == kLinkError);
    VERIFIE(contient(echoue([&] { link_pending(jamais, ICI); }), "liaison jamais ouverte"));
    link_close(jamais);
    VERIFIE(!link_is_open(jamais));
    link_listener_close(ecoute);
    VERIFIE(!link_listener_is_open(ecoute) && to_string(ecoute) == "écoute fermée (le port " + std::to_string(port) + ")");
    VERIFIE(contient(echoue([&] { link_accept(ecoute, 0, serveur, ICI); }), "écoute (le port " + std::to_string(port) + ") : fermée"));
    VERIFIE(contient(echoue([&] { link_tcp_connect("127.0.0.1", port, 1000, ICI); }, &code), "connexion impossible : connexion refusée par 127.0.0.1:") &&
            code == kLinkError);
    VERIFIE(contient(echoue([&] { link_tcp_connect("hote.inconnu.invalid", 80, 1000, ICI); }), "adresse inconnue « hote.inconnu.invalid »"));
    VERIFIE(contient(echoue([&] { link_tcp_connect("127.0.0.1", 0, 1000, ICI); }), "le port 0 n'existe pas (de 1 à 65535)"));
    VERIFIE(contient(echoue([&] { link_tcp_connect("", 80, 1000, ICI); }), "l'adresse est vide"));
    // Un port déjà pris.
    int32_t p2 = 0, p3 = 0;
    const Listener a = link_tcp_listen(0, "127.0.0.1", p2, ICI);
    VERIFIE(contient(echoue([&] { link_tcp_listen(p2, "127.0.0.1", p3, ICI); }), "écoute impossible : le port " + std::to_string(p2) + " est déjà pris"));
    VERIFIE(contient(echoue([&] { link_tcp_listen(70000, "", p3, ICI); }), "le port 70000 n'existe pas (de 0 à 65535)"));
    VERIFIE(contient(echoue([&] { link_tcp_listen(0, "pas une adresse", p3, ICI); }), "adresse locale inconnue"));
    const Listener nulle;
    VERIFIE(contient(echoue([&] { link_accept(nulle, 0, serveur, ICI); }), "écoute jamais ouverte"));
    {
        // L'attente sur plusieurs connexions à la fois (0.36), au niveau du transport : ce dont se sert le
        // serveur HTTP. Personne : le délai passe. Un client se présente : vrai. Des octets, ou la fermeture de
        // l'autre bout : le flux est dit prêt, et le reste tant que rien n'est lu.
        using fl::link::Stream;
        const std::unique_ptr<fl::link::Listener> e = fl::link::listenTcp("127.0.0.1", 0);
        std::vector<bool> prets;
        auto debut = std::chrono::steady_clock::now();
        VERIFIE(!fl::link::waitAny(e.get(), {}, prets, 80) && prets.empty());
        VERIFIE(depuis(debut) >= 70 && depuis(debut) < 1500);
        std::unique_ptr<Stream> c1 = fl::link::connectTcp("127.0.0.1", e->port(), 1000);
        VERIFIE(fl::link::waitAny(e.get(), {}, prets, 1000));
        const std::unique_ptr<Stream> s1 = e->accept(1000);
        const std::unique_ptr<Stream> c2 = fl::link::connectTcp("127.0.0.1", e->port(), 1000);
        VERIFIE(fl::link::waitAny(e.get(), {s1.get()}, prets, 1000) && prets.size() == 1 && !prets[0]);
        const std::unique_ptr<Stream> s2 = e->accept(1000);
        VERIFIE(s1 && s2);
        debut = std::chrono::steady_clock::now();
        VERIFIE(!fl::link::waitAny(e.get(), {s1.get(), s2.get()}, prets, 60) && !prets[0] && !prets[1] && depuis(debut) >= 50);
        VERIFIE(!fl::link::waitAny(e.get(), {s1.get(), s2.get()}, prets, 0) && !prets[0] && !prets[1]);   // sans attendre
        VERIFIE(c2->send("x", 1, 1000) == 1);
        VERIFIE(!fl::link::waitAny(e.get(), {s1.get(), s2.get()}, prets, 1000) && !prets[0] && prets[1]);
        VERIFIE(!fl::link::waitAny(nullptr, {s2.get(), s1.get()}, prets, 1000) && prets[0] && !prets[1]);   // sans écoute, dans l'autre ordre
        // Un fil attend sans limite ; l'autre bout ferme : l'attente finit, et la lecture dit « fermé ».
        std::thread fermeur([&] {
            wait_ms(60);
            c1.reset();
        });
        debut = std::chrono::steady_clock::now();
        VERIFIE(!fl::link::waitAny(nullptr, {s1.get()}, prets, -1) && prets[0] && depuis(debut) >= 40 && depuis(debut) < 3000);
        fermeur.join();
        char octet = 0;
        bool ferme = false;
        VERIFIE(s1->receive(&octet, 1, 0, ferme) == 0 && ferme);
        // Un flux qui n'est pas une connexion (un programme lancé) : dit prêt, sans attendre ; un flux nul : jamais.
        fl::link::ProcessSettings dormeur;
        dormeur.command = "sleep 5";
        const std::unique_ptr<Stream> programme = fl::link::startProcess(dormeur);
        debut = std::chrono::steady_clock::now();
        VERIFIE(!fl::link::waitAny(e.get(), {programme.get(), s2.get(), nullptr}, prets, 2000) && prets[0] && prets[1] && !prets[2]);
        VERIFIE(!fl::link::waitAny(nullptr, {programme.get()}, prets, 2000) && prets[0]);
        VERIFIE(!fl::link::waitAny(nullptr, {}, prets, 2000) && prets.empty());   // rien à regarder : rien à attendre
        VERIFIE(depuis(debut) < 500);
        programme->terminate();
        int fin = 0;
        VERIFIE(programme->exited(3000, fin));
        // Beaucoup de connexions à la fois : celle qui parle est la seule dite prête.
        std::vector<std::unique_ptr<Stream>> clients, servis;
        std::vector<Stream*> tous;
        for (int k = 0; k < 60; ++k) {
            clients.push_back(fl::link::connectTcp("127.0.0.1", e->port(), 1000));
            servis.push_back(e->accept(1000));
            VERIFIE(servis.back() != nullptr);
            tous.push_back(servis.back().get());
        }
        VERIFIE(clients[41]->send("ici", 3, 1000) == 3);
        VERIFIE(!fl::link::waitAny(e.get(), tous, prets, 1000));
        int nombre = 0;
        for (const bool pret : prets) nombre += pret ? 1 : 0;
        VERIFIE(nombre == 1 && prets[41]);
    }
    std::puts("tcp : ok");
}

// --- Pipes nommés ----------------------------------------------------------------------------------

static void pipes()
{
    const std::string nom = "filaire-banc-" + std::to_string(::getpid());
    const std::string chemin = "/tmp/" + nom;
    ::unlink(chemin.c_str());
    // Pas de serveur : le délai passe.
    Link client;
    auto t0 = std::chrono::steady_clock::now();
    VERIFIE(link_pipe_open(nom, 80, client, ICI) && !link_is_open(client));
    VERIFIE(depuis(t0) >= 75 && depuis(t0) < 600);
    {
        // Le client attend que le serveur crée le pipe.
        Link tardif;
        bool depasse = true;
        Task t("la tâche « client »", [&] { depasse = link_pipe_open(nom, 5000, tardif, ICI); });
        wait_ms(60);
        const Listener serveur = link_pipe_listen(nom, ICI);
        VERIFIE(to_string(serveur) == "écoute ouverte (le pipe « " + nom + " »)");
        Link cote;
        VERIFIE(!link_accept(serveur, 3000, cote, ICI));
        t.join();
        VERIFIE(!depasse && link_is_open(tardif));
        std::string n, nature, ici, labas;
        link_info(tardif, n, nature, ici, labas, ICI);
        VERIFIE(n == "le pipe « " + nom + " »" && nature == "pipe nommé" && ici.empty() && labas.empty());
        // Deux clients : chacun sa conversation.
        Link second, cote2;
        VERIFIE(!link_pipe_open(nom, 1000, second, ICI));
        VERIFIE(!link_accept(serveur, 3000, cote2, ICI));
        std::string texte;
        bool fermee = false;
        VERIFIE(!link_write_line(tardif, "du premier", "lf", -1, ICI));
        VERIFIE(!link_write_line(second, "du second", "lf", -1, ICI));
        VERIFIE(!link_read_line(cote2, "lf", 2000, texte, fermee, ICI) && texte == "du second");
        VERIFIE(!link_read_line(cote, "lf", 2000, texte, fermee, ICI) && texte == "du premier");
        VERIFIE(!link_write_line(cote, "au premier", "lf", -1, ICI));
        VERIFIE(!link_read_line(tardif, "lf", 2000, texte, fermee, ICI) && texte == "au premier");
        VERIFIE(link_read(second, 10, 30, texte, fermee, ICI));
        // Le nom est pris tant que le serveur vit.
        VERIFIE(contient(echoue([&] { link_pipe_listen(nom, ICI); }), "création du pipe impossible : le pipe « " + nom + " » est déjà créé par un autre programme"));
        // Sous Linux, un pipe nommé sait finir son émission.
        VERIFIE(!link_finish(second, 1000, ICI));
        VERIFIE(!link_read(cote2, 10, 2000, texte, fermee, ICI) && fermee);
        link_listener_close(serveur);
    }
    struct stat st {};
    VERIFIE(::stat(chemin.c_str(), &st) != 0);   // le serveur fermé, son fichier est parti
    // Le fichier d'un serveur disparu se remplace ; un fichier qui n'est pas un pipe se respecte.
    {
        const int fd = ::socket(AF_UNIX, SOCK_STREAM, 0);
        sockaddr_un a{};
        a.sun_family = AF_UNIX;
        std::snprintf(a.sun_path, sizeof a.sun_path, "%s", chemin.c_str());
        VERIFIE(::bind(fd, reinterpret_cast<const sockaddr*>(&a), sizeof a) == 0);
        ::close(fd);   // « disparu » sans ménage : le fichier reste, plus personne n'écoute
        VERIFIE(::stat(chemin.c_str(), &st) == 0);
        Link personne;
        VERIFIE(link_pipe_open(nom, 30, personne, ICI));
        const Listener nouveau = link_pipe_listen(nom, ICI);
        Link c, cote;
        VERIFIE(!link_pipe_open(nom, 1000, c, ICI) && !link_accept(nouveau, 1000, cote, ICI));
    }
    VERIFIE(::stat(chemin.c_str(), &st) != 0);
    {
        const int fd = ::open(chemin.c_str(), O_CREAT | O_WRONLY, 0600);
        ::close(fd);
        VERIFIE(contient(echoue([&] { link_pipe_listen(nom, ICI); }), "« " + chemin + " » existe et n'est pas un pipe"));
        ::unlink(chemin.c_str());
    }
    // Un chemin complet ; un nom vide ; un nom trop long.
    {
        const std::string ailleurs = "/tmp/filaire-banc-dir-" + std::to_string(::getpid());
        ::mkdir(ailleurs.c_str(), 0700);
        const Listener s = link_pipe_listen(ailleurs + "/canal", ICI);
        Link c, cote;
        VERIFIE(!link_pipe_open(ailleurs + "/canal", 1000, c, ICI));
        VERIFIE(!link_accept(s, 1000, cote, ICI));
        link_listener_close(s);
        ::rmdir(ailleurs.c_str());
    }
    VERIFIE(contient(echoue([&] { link_pipe_listen("", ICI); }), "un pipe nommé a un nom"));
    VERIFIE(contient(echoue([&] { link_pipe_open(std::string(300, 'n'), 0, client, ICI); }), "est trop long"));
    std::puts("pipes : ok");
}

// --- Programmes lancés -----------------------------------------------------------------------------

static void programmes()
{
    std::string texte, erreur;
    bool fermee = false;
    int32_t code = -1;
    {
        const Link cat = link_process_start("cat", "", false, ICI);
        VERIFIE(to_string(cat) == "liaison ouverte (le programme « cat »)");
        VERIFIE(!link_write_line(cat, "écho ?", "lf", -1, ICI));
        VERIFIE(!link_read_line(cat, "lf", 3000, texte, fermee, ICI) && texte == "écho ?");
        VERIFIE(link_process_wait(cat, 50, code, ICI));   // il tourne encore
        VERIFIE(!link_finish(cat, 1000, ICI));            // son entrée fermée, cat finit
        VERIFIE(!link_read(cat, 10, 3000, texte, fermee, ICI) && fermee);
        VERIFIE(!link_process_wait(cat, 3000, code, ICI) && code == 0);
        VERIFIE(!link_process_wait(cat, 0, code, ICI) && code == 0);   // une seconde fois : le même code
    }
    {
        const Link p = link_process_start("echo sortie; echo erreur >&2; exit 3", "", true, ICI);
        std::string tout, morceau;
        while (!link_read(p, 4096, 3000, morceau, fermee, ICI) && !fermee) tout += morceau;
        VERIFIE(fermee && tout == "sortie\nerreur\n");
        VERIFIE(!link_process_wait(p, 3000, code, ICI) && code == 3);
    }
    {
        // Son dossier de travail ; une commande que le système ne connaît pas.
        const Link p = link_process_start("pwd", "/usr", false, ICI);
        VERIFIE(!link_read_line(p, "lf", 3000, texte, fermee, ICI) && texte == "/usr");
        const Link q = link_process_start("commande-qui-n-existe-pas-filaire", "", true, ICI);
        VERIFIE(!link_process_wait(q, 3000, code, ICI) && code == 127);
        VERIFIE(contient(echoue([&] { link_process_start("pwd", "/dossier/qui/n/existe/pas", false, ICI); }),
                         "lancement de « pwd » impossible : le dossier « /dossier/qui/n/existe/pas » ne s'ouvre pas"));
        VERIFIE(contient(echoue([&] { link_process_start("", "", false, ICI); }), "la commande est vide"));
    }
    {
        // Arrêter un programme qui ne finirait pas ; écrire à un programme qui a fini.
        const Link p = link_process_start("sleep 30", "", false, ICI);
        auto t0 = std::chrono::steady_clock::now();
        VERIFIE(link_process_wait(p, 80, code, ICI));
        link_process_stop(p, ICI);
        VERIFIE(!link_process_wait(p, 3000, code, ICI) && code == 128 + 15);
        VERIFIE(depuis(t0) < 2500);
        std::string m;
        for (int k = 0; k < 50 && m.empty(); ++k) {
            m = echoue([&] { link_write(p, "x\n", 1000, ICI); });
            if (m == "(rien)") m.clear(), wait_ms(10);
        }
        VERIFIE(contient(m, "le programme « sleep 30 » ne lit plus son entrée ; la liaison est fermée"));
        // Un programme qui ignore SIGTERM : le second arrêt est sans appel.
        const Link tetu = link_process_start("trap '' TERM; echo pret; while :; do sleep 1; done", "", false, ICI);
        VERIFIE(!link_read_line(tetu, "lf", 3000, texte, fermee, ICI) && texte == "pret");
        link_process_stop(tetu, ICI);
        VERIFIE(link_process_wait(tetu, 300, code, ICI));
        link_process_stop(tetu, ICI);
        VERIFIE(!link_process_wait(tetu, 3000, code, ICI) && code == 128 + 9);
    }
    {
        // Les blocs d'un port série, sur un programme ; ceux d'un programme, sur une connexion.
        const Link cat = link_process_start("cat", "", false, ICI);
        VERIFIE(contient(echoue([&] { link_serial_set_lines(cat, true, true, ICI); }), "liaison (le programme « cat ») : ce bloc demande un port série"));
        VERIFIE(contient(echoue([&] { link_serial_break(cat, 0, ICI); }), "un break dure de 1 à 5000 ms"));
        int32_t port = 0;
        const Listener e = link_tcp_listen(0, "127.0.0.1", port, ICI);
        const Link c = link_tcp_connect("127.0.0.1", port, 1000, ICI);
        VERIFIE(contient(echoue([&] { link_process_wait(c, 0, code, ICI); }), "ce bloc demande un programme lancé"));
        VERIFIE(contient(echoue([&] { link_process_stop(c, ICI); }), "ce bloc demande un programme lancé"));
    }
    // Tout ce qu'un programme écrit sur sa sortie, jusqu'à ce qu'il la ferme.
    const auto toute_la_sortie = [&](const Link& p) {
        std::string tout, morceau;
        bool fin = false;
        while (!link_read(p, 4096, 5000, morceau, fin, ICI) && !fin) tout += morceau;
        return tout;
    };
    {
        // Sans interpréteur (0.36) : chaque argument arrive tel quel, quoi qu'il contienne. Le programme est
        // ici l'interpréteur lui-même, à qui l'on fait écrire ses arguments un par un : aucun n'est relu.
        const std::vector<std::string> durs = {"simple", "", "deux mots", "gui\"llemet", "apo'strophe", "fin\\", "$HOME `date` $(id)", "a;b|c&d>e", "*",
                                               "é « ç » 𝄞", "tab\tici", "ligne\nsuivante", "--option=valeur avec espace", " ", "~"};
        std::vector<std::string> arguments = {"-c", "for a in \"$@\"; do printf '[%s]\\n' \"$a\"; done", "sh"};
        arguments.insert(arguments.end(), durs.begin(), durs.end());
        const Link p = link_process_start_args("sh", arguments, "", false, ICI);   // cherché dans les dossiers de PATH
        VERIFIE(to_string(p) == "liaison ouverte (le programme « sh »)");
        std::string attendu;
        for (const std::string& a : durs) attendu += "[" + a + "]\n";
        VERIFIE(toute_la_sortie(p) == attendu);
        VERIFIE(!link_process_wait(p, 3000, code, ICI) && code == 0);
        // Désigné par son chemin ; son dossier de travail ; sa sortie d'erreur jointe à sa sortie.
        const Link q = link_process_start_args("/bin/sh", {"-c", "pwd; echo grogne >&2; exit 4"}, "/usr", true, ICI);
        VERIFIE(toute_la_sortie(q) == "/usr\ngrogne\n");
        VERIFIE(!link_process_wait(q, 3000, code, ICI) && code == 4);
        // Son entrée et sa sortie, comme pour une commande ; l'arrêter l'atteint lui-même.
        const Link cat = link_process_start_args("cat", {}, "", false, ICI);
        VERIFIE(!link_write_line(cat, "écho ?", "lf", -1, ICI));
        VERIFIE(!link_read_line(cat, "lf", 3000, texte, fermee, ICI) && texte == "écho ?");
        link_process_stop(cat, ICI);
        VERIFIE(!link_process_wait(cat, 3000, code, ICI) && code == 128 + 15);
    }
    {
        // Les refus : un programme que le système n'a pas (cherché, ou désigné par son chemin), un fichier
        // qui n'est pas un programme, un dossier de travail qui n'existe pas, un nom vide, un caractère nul.
        int32_t c = 0;
        VERIFIE(echoue([&] { link_process_start_args("programme-qui-n-existe-pas-filaire", {"x"}, "", false, ICI); }, &c) ==
                "lancement de « programme-qui-n-existe-pas-filaire » impossible : le programme « programme-qui-n-existe-pas-filaire » est introuvable sur cette machine");
        VERIFIE(c == kLinkError);
        VERIFIE(contient(echoue([&] { link_process_start_args("./absent-du-banc", {}, "", false, ICI); }), "le programme « ./absent-du-banc » est introuvable sur cette machine"));
        {
            std::FILE* f = std::fopen("pas-un-programme-du-banc", "w");
            VERIFIE(f != nullptr);
            std::fputs("echo bonjour\n", f);
            std::fclose(f);
        }
        VERIFIE(contient(echoue([&] { link_process_start_args("./pas-un-programme-du-banc", {}, "", false, ICI); }),
                         "« ./pas-un-programme-du-banc » ne se laisse pas exécuter"));
        VERIFIE(::chmod("pas-un-programme-du-banc", 0755) == 0);
        VERIFIE(contient(echoue([&] { link_process_start_args("./pas-un-programme-du-banc", {}, "", false, ICI); }),
                         "« ./pas-un-programme-du-banc » n'est pas un programme (un script sans sa première ligne « #! » ?)"));
        // Un fichier du dossier courant ne se lance pas par son seul nom : il n'est pas dans PATH.
        VERIFIE(contient(echoue([&] { link_process_start_args("pas-un-programme-du-banc", {}, "", false, ICI); }), "est introuvable sur cette machine"));
        VERIFIE(::unlink("pas-un-programme-du-banc") == 0);
        VERIFIE(contient(echoue([&] { link_process_start_args("sh", {"-c", "pwd"}, "/dossier/qui/n/existe/pas", false, ICI); }),
                         "lancement de « sh » impossible : le dossier « /dossier/qui/n/existe/pas » ne s'ouvre pas"));
        VERIFIE(echoue([&] { link_process_start_args("", {"x"}, "", false, ICI); }) == "lancement impossible : le nom du programme est vide");
        VERIFIE(contient(echoue([&] { link_process_start_args("sh", {"-c", std::string("echo a\0b", 8)}, "", false, ICI); }),
                         "un argument de « sh » contient un caractère nul"));
        VERIFIE(contient(echoue([&] { link_process_start(std::string("echo a\0b", 8), "", false, ICI); }), "la commande contient un caractère nul"));
    }
    {
        // Au niveau du transport : des variables d'environnement pour lui seul (ajoutée, remplacée, retirée ;
        // la dernière donnée l'emporte), et sa sortie d'erreur dans un fichier, où chaque lancement ajoute.
        VERIFIE(::setenv("FILAIRE_RETIREE", "x", 1) == 0 && ::setenv("FILAIRE_GARDEE", "là", 1) == 0);
        fl::link::ProcessSettings c;
        c.program = "sh";
        c.arguments = {"-c", "printf '%s|%s|%s\\n' \"$FILAIRE_ESSAI\" \"${FILAIRE_RETIREE-absente}\" \"$FILAIRE_GARDEE\"; echo grogne >&2; exit 3"};
        c.environment = {{"FILAIRE_ESSAI", "é = 1"}, {"FILAIRE_RETIREE", ""}, {"FILAIRE_ESSAI", "le dernier dit vrai"}};
        c.errorsPath = "erreurs-du-banc.txt";
        for (int tour = 0; tour < 2; ++tour) {
            const std::unique_ptr<fl::link::Stream> p = fl::link::startProcess(c);
            std::string tout;
            char tampon[256];
            bool fin = false;
            while (!fin) tout.append(tampon, p->receive(tampon, sizeof tampon, 3000, fin));
            VERIFIE(tout == "le dernier dit vrai|absente|là\n");
            int sortie = -1;
            VERIFIE(p->exited(3000, sortie) && sortie == 3);
        }
        VERIFIE(::getenv("FILAIRE_ESSAI") == nullptr && std::string(::getenv("FILAIRE_RETIREE")) == "x");   // le nôtre n'a pas changé
        std::string erreurs;
        capture_command(std::string("cat erreurs-du-banc.txt"), erreurs);
        VERIFIE(erreurs == "grogne\ngrogne");
        struct stat st {};
        VERIFIE(::stat("erreurs-du-banc.txt", &st) == 0 && (st.st_mode & 0077) == 0);   // à nous seuls
        VERIFIE(::unlink("erreurs-du-banc.txt") == 0);
        // Sans variable ajoutée, il reçoit notre environnement tel quel ; sa sortie d'erreur jointe à sa sortie.
        c.environment.clear();
        c.errorsPath.clear();
        c.mergeErrors = true;
        {
            const std::unique_ptr<fl::link::Stream> p = fl::link::startProcess(c);
            char tampon[256];
            bool fin = false;
            std::string tout;
            while (!fin) tout.append(tampon, p->receive(tampon, sizeof tampon, 3000, fin));
            VERIFIE(tout == "|x|là\ngrogne\n");
        }
        c.mergeErrors = false;
        VERIFIE(::unsetenv("FILAIRE_RETIREE") == 0 && ::unsetenv("FILAIRE_GARDEE") == 0);
        const auto refus = [&]() -> std::string {
            try {
                fl::link::startProcess(c);
            } catch (const fl::link::Missing&) {
                return "(introuvable)";
            } catch (const fl::link::Failure& e) {
                return e.what();
            }
            return "(rien)";
        };
        c.errorsPath = "/dossier/qui/n/existe/pas/erreurs.txt";
        VERIFIE(contient(refus(), "le fichier « /dossier/qui/n/existe/pas/erreurs.txt » ne s'ouvre pas"));
        c.errorsPath.clear();
        c.environment = {{"A=B", "x"}};
        VERIFIE(refus() == "nom de variable d'environnement incorrect : « A=B »");
        c.environment = {{"A", std::string("x\0y", 3)}};
        VERIFIE(refus() == "la variable d'environnement « A » contient un caractère nul");
        c.environment.clear();
        c.program = "programme-qui-n-existe-pas-filaire";
        VERIFIE(refus() == "(introuvable)");
    }
    // Beaucoup de programmes à la suite : aucun descripteur ne fuit, aucun « zombie » ne reste.
    const auto ouverts = [] {
        int n = 0;
        for (int fd = 0; fd < 256; ++fd)
            if (::fcntl(fd, F_GETFD) != -1) ++n;
        return n;
    };
    const int avant = ouverts();
    for (int k = 0; k < 40; ++k) {
        const Link p = link_process_start(k % 2 ? "cat" : "echo fini", "", false, ICI);
        if (k % 2 == 0) VERIFIE(!link_read_line(p, "lf", 3000, texte, fermee, ICI) && texte == "fini");
    }
    for (int k = 0; k < 20; ++k) {   // sans interpréteur, avec un fichier d'erreurs, et les lancements qui échouent
        fl::link::ProcessSettings c;
        c.program = k % 4 == 3 ? "programme-qui-n-existe-pas-filaire" : "echo";
        c.arguments = {"fini"};
        c.errorsPath = "erreurs-du-banc.txt";
        c.environment = {{"FILAIRE_ESSAI", std::to_string(k)}};
        try {
            const std::unique_ptr<fl::link::Stream> p = fl::link::startProcess(c);
            int sortie = -1;
            VERIFIE(k % 4 != 3 && p->exited(3000, sortie) && sortie == 0);
        } catch (const fl::link::Missing&) {
            VERIFIE(k % 4 == 3);
        }
    }
    ::unlink("erreurs-du-banc.txt");
    VERIFIE(ouverts() == avant);
    wait_ms(150);
    { const Link dernier = link_process_start("true", "", false, ICI); }   // le lancement suivant relève ceux qui ont fini
    wait_ms(100);
    { const Link dernier = link_process_start("true", "", false, ICI); int32_t c = 0; link_process_wait(dernier, 2000, c, ICI); }
    {
        std::string zombies;
        capture_command("ps -o stat= --ppid " + std::to_string(::getpid()) + " | grep -c Z", zombies);
        VERIFIE(zombies == "0" || zombies == "1");   // au plus le tout dernier, relevé au prochain lancement
    }
    std::puts("programmes : ok");
}

// --- Port série, par un pseudo-terminal ------------------------------------------------------------

static void serie()
{
    const int maitre = ::posix_openpt(O_RDWR | O_NOCTTY);
    VERIFIE(maitre >= 0 && ::grantpt(maitre) == 0 && ::unlockpt(maitre) == 0);
    const std::string esclave = ::ptsname(maitre);
    const auto lire = [maitre](std::size_t n) {
        std::string s;
        char c;
        while (s.size() < n && ::read(maitre, &c, 1) == 1) s += c;
        return s;
    };
    const auto ecrire = [maitre](const std::string& s) { VERIFIE(::write(maitre, s.data(), s.size()) == static_cast<ssize_t>(s.size())); };
    std::string texte;
    bool fermee = false;
    {
        const Link port = link_serial_open("", esclave, 9600, 8, 1, "none", "none", true, true, ICI);
        VERIFIE(to_string(port) == "liaison ouverte (" + esclave + " à 9600 bauds (8N1))");
        std::string n, nature, a, b;
        link_info(port, n, nature, a, b, ICI);
        VERIFIE(nature == "port série");
        // Des octets tels quels : ni écho, ni traduction des fins de ligne. (L'autre bout lit pendant
        // l'écriture : selon le système, elle attend ou non que le pseudo-terminal soit vidé.)
        {
            std::string vu;
            Task autre("la tâche « autre bout »", [&] { vu = lire(6); });
            VERIFIE(!link_write(port, std::string("AT\r\n\x00\xff", 6), 3000, ICI));
            autre.join();
            VERIFIE(vu == std::string("AT\r\n\x00\xff", 6));
        }
        ecrire("OK\r\n\x03\x11\x13");
        VERIFIE(!link_read_line(port, "crlf", 2000, texte, fermee, ICI) && texte == "OK");
        VERIFIE(!link_read_exact(port, 3, 2000, texte, fermee, ICI) && texte == "\x03\x11\x13");
        VERIFIE(link_read(port, 10, 40, texte, fermee, ICI) && !fermee);
        ecrire("en attente");
        wait_ms(30);
        VERIFIE(link_pending(port, ICI) == 10);
        link_discard(port, ICI);
        VERIFIE(link_pending(port, ICI) == 0);
        // Le réglage câblé remplace celui des propriétés ; le port est à nous seuls.
        VERIFIE(contient(echoue([&] { link_serial_open(esclave, "/dev/autre", 9600, 8, 1, "none", "none", true, true, ICI); }),
                         "ouverture du port série impossible : le port « " + esclave + " » est occupé"));
        // Finir l'émission n'a pas de sens sur un port série.
        VERIFIE(contient(echoue([&] { link_finish(port, 100, ICI); }), "l'émission ne se finit pas à part sur un port série : fermez la liaison"));
        // Un pseudo-terminal n'a pas de lignes de contrôle : le refus est une erreur, la liaison reste ouverte.
        VERIFIE(contient(echoue([&] { link_serial_set_lines(port, false, false, ICI); }), "ne laisse pas régler DTR et RTS"));
        VERIFIE(link_is_open(port));
    }
    {
        // 7E2, contrôle de flux logiciel : les réglages arrivent au système. (Un pseudo-terminal de Linux
        // garde le débit, les bits de stop et le contrôle de flux, mais force 8 bits sans parité.)
        const Link port = link_serial_open(esclave, "", 19200, 7, 2, "even", "xonxoff", false, false, ICI);
        termios t{};
        VERIFIE(::tcgetattr(maitre, &t) == 0);
        VERIFIE(::cfgetospeed(&t) == B19200 && (t.c_cflag & CSTOPB) && (t.c_cflag & CREAD) && (t.c_cflag & CLOCAL));
        VERIFIE((t.c_iflag & IXON) && (t.c_iflag & IXOFF) && !(t.c_lflag & (ICANON | ECHO | ISIG)) && !(t.c_oflag & OPOST));
        VERIFIE(to_string(port) == "liaison ouverte (" + esclave + " à 19200 bauds (7E2))");
    }
    // Les refus.
    VERIFIE(contient(echoue([&] { link_serial_open("", "", 9600, 8, 1, "none", "none", true, true, ICI); }), "le nom du port série est vide"));
    VERIFIE(contient(echoue([&] { link_serial_open("/dev/ttyFILAIRE99", "", 9600, 8, 1, "none", "none", true, true, ICI); }), "n'existe pas (appareil branché ?)"));
    VERIFIE(contient(echoue([&] { link_serial_open("/dev/null", "", 9600, 8, 1, "none", "none", true, true, ICI); }), "« /dev/null » n'est pas un port série"));
    VERIFIE(contient(echoue([&] { link_serial_open(esclave, "", 12345, 8, 1, "none", "none", true, true, ICI); }), "débit de 12345 bauds inconnu de ce système"));
    VERIFIE(contient(echoue([&] { link_serial_open(esclave, "", 9600, 9, 1, "none", "none", true, true, ICI); }), "9 bits de données : de 5 à 8"));
    VERIFIE(contient(echoue([&] { link_serial_open(esclave, "", 9600, 8, 3, "none", "none", true, true, ICI); }), "3 bits de stop : 1 ou 2"));
    VERIFIE(contient(echoue([&] { link_serial_open(esclave, "", 9600, 8, 1, "mark", "none", true, true, ICI); }), "parité « mark » inconnue"));
    VERIFIE(contient(echoue([&] { link_serial_open(esclave, "", 9600, 8, 1, "none", "dtr", true, true, ICI); }), "contrôle de flux « dtr » inconnu"));
    VERIFIE(contient(echoue([&] { link_serial_open(esclave, "", 0, 8, 1, "none", "none", true, true, ICI); }), "débit de 0 bauds"));
    {
        // Le port disparaît (l'adaptateur USB débranché) : la lecture qui attendait échoue, la liaison se ferme.
        const Link port = link_serial_open(esclave, "", 115200, 8, 1, "none", "none", true, true, ICI);
        std::string m;
        Task lecteur("la tâche « lecteur »", [&] { m = echoue([&] { link_read(port, 10, 5000, texte, fermee, ICI); }); });
        wait_ms(60);
        ::close(maitre);
        lecteur.join();
        VERIFIE(contient(m, "ne répond plus (câble ou adaptateur USB débranché ?) ; la liaison est fermée"));
        VERIFIE(!link_is_open(port));
    }
    const std::vector<std::string> ports = link_serial_ports(ICI);   // ceux de cette machine, quels qu'ils soient
    std::printf("série : %d port(s) sur cette machine\n", static_cast<int>(ports.size()));
    std::puts("série : ok");
}

// --- UDP -------------------------------------------------------------------------------------------

static void udp()
{
    int32_t pa = 0, pb = 0;
    const Udp a = link_udp_open(0, "127.0.0.1", false, false, 1, pa, ICI);
    const Udp b = link_udp_open(0, "", false, false, 1, pb, ICI);
    VERIFIE(pa > 0 && pb > 0 && pa != pb);
    VERIFIE(to_string(a) == "socket UDP ouvert (le port UDP " + std::to_string(pa) + ")");
    std::string donnees, hote;
    int32_t port = 0;
    link_udp_send(a, "premier", "127.0.0.1", pb, ICI);
    link_udp_send(a, std::string("\x00\x01", 2), "localhost", pb, ICI);
    link_udp_send(a, "", "127.0.0.1", pb, ICI);   // un datagramme vide est un datagramme
    VERIFIE(!link_udp_receive(b, 2000, donnees, hote, port, ICI) && donnees == "premier" && hote == "127.0.0.1" && port == pa);
    VERIFIE(!link_udp_receive(b, 2000, donnees, hote, port, ICI) && donnees == std::string("\x00\x01", 2));
    VERIFIE(!link_udp_receive(b, 2000, donnees, hote, port, ICI) && donnees.empty() && port == pa);
    link_udp_send(b, "réponse", hote, port, ICI);
    VERIFIE(!link_udp_receive(a, 2000, donnees, hote, port, ICI) && donnees == "réponse" && port == pb);
    auto t0 = std::chrono::steady_clock::now();
    VERIFIE(link_udp_receive(a, 70, donnees, hote, port, ICI) && donnees.empty() && hote.empty() && port == 0);
    VERIFIE(depuis(t0) >= 65 && depuis(t0) < 500);
    VERIFIE(link_udp_receive(a, 0, donnees, hote, port, ICI));
    // Le plus gros datagramme passe ; un octet de plus, non.
    const std::string gros(65507, 'g');
    link_udp_send(a, gros, "127.0.0.1", pb, ICI);
    VERIFIE(!link_udp_receive(b, 2000, donnees, hote, port, ICI) && donnees == gros);
    int32_t code = 0;
    VERIFIE(contient(echoue([&] { link_udp_send(a, gros + "x", "127.0.0.1", pb, ICI); }, &code), "datagramme de 65508 octets : 65 507 au plus") &&
            code == kLinkError);
    VERIFIE(link_udp_is_open(a));
    // Personne n'écoute ce port : l'envoi part quand même, et la réception suivante n'en souffre pas.
    int32_t libre = 0;
    {
        const Udp c = link_udp_open(0, "127.0.0.1", false, false, 1, libre, ICI);
    }
    link_udp_send(a, "perdu", "127.0.0.1", libre, ICI);
    wait_ms(30);
    link_udp_send(b, "après", "127.0.0.1", pa, ICI);
    VERIFIE(!link_udp_receive(a, 2000, donnees, hote, port, ICI) && donnees == "après");
    // Les refus.
    VERIFIE(contient(echoue([&] { link_udp_send(a, "x", "hote.inconnu.invalid", 9, ICI); }), "adresse inconnue « hote.inconnu.invalid »"));
    VERIFIE(contient(echoue([&] { link_udp_send(a, "x", "127.0.0.1", 0, ICI); }), "le port 0 n'existe pas"));
    VERIFIE(contient(echoue([&] { link_udp_open(pa, "127.0.0.1", false, false, 1, port, ICI); }), "le port UDP " + std::to_string(pa) + " est déjà pris"));
    VERIFIE(contient(echoue([&] { link_udp_open(0, "pas.une.adresse", false, false, 1, port, ICI); }), "une adresse IPv4 est attendue"));
    VERIFIE(contient(echoue([&] { link_udp_group(a, "192.168.1.1", "", true, ICI); }), "« 192.168.1.1 » n'est pas une adresse de groupe"));
    VERIFIE(contient(echoue([&] { link_udp_group(a, "239.1.2.3", "interface", true, ICI); }), "l'adresse IPv4 d'une interface de cette machine est attendue"));
    // La diffusion demande qu'on l'ait dit à l'ouverture.
    const std::string refus = echoue([&] { link_udp_send(a, "x", "255.255.255.255", pb, ICI); });
    VERIFIE(refus == "(rien)" || contient(refus, "le socket s'ouvre avec « Diffusion »") || contient(refus, "envoi à 255.255.255.255"));
    // Un groupe, sur l'interface locale, si le système s'y prête ; deux récepteurs sur le même port.
    {
        int32_t pg = 0, pg2 = 0, pe = 0;
        const Udp r1 = link_udp_open(0, "", false, true, 1, pg, ICI);
        const Udp r2 = link_udp_open(pg, "", false, true, 1, pg2, ICI);
        VERIFIE(pg2 == pg);
        const Udp e = link_udp_open(0, "127.0.0.1", false, false, 1, pe, ICI);
        const std::string j1 = echoue([&] { link_udp_group(r1, "239.255.42.42", "127.0.0.1", true, ICI); });
        const std::string j2 = echoue([&] { link_udp_group(r2, "239.255.42.42", "127.0.0.1", true, ICI); });
        if (j1 == "(rien)" && j2 == "(rien)") {
            link_udp_send(e, "à tous", "239.255.42.42", pg, ICI);
            const bool d1 = link_udp_receive(r1, 500, donnees, hote, port, ICI);
            const std::string recu1 = donnees;
            const bool d2 = link_udp_receive(r2, 500, donnees, hote, port, ICI);
            if (!d1 && !d2) {
                VERIFIE(recu1 == "à tous" && donnees == "à tous");
                std::puts("udp : groupe de diffusion reçu par les deux récepteurs");
            } else {
                std::puts("udp : groupe rejoint, mais ce système n'achemine pas la diffusion locale");
            }
            link_udp_group(r1, "239.255.42.42", "127.0.0.1", false, ICI);
            VERIFIE(contient(echoue([&] { link_udp_group(r1, "239.255.42.42", "127.0.0.1", false, ICI); }), "impossible de quitter le groupe"));
        } else {
            std::printf("udp : groupe non rejoint ici (%s)\n", j1.c_str());
        }
    }
    link_udp_close(a);
    VERIFIE(!link_udp_is_open(a) && to_string(a) == "socket UDP fermé (le port UDP " + std::to_string(pa) + ")");
    VERIFIE(contient(echoue([&] { link_udp_send(a, "x", "127.0.0.1", pb, ICI); }), "socket UDP (le port UDP " + std::to_string(pa) + ") : fermé"));
    const Udp jamais;
    VERIFIE(contient(echoue([&] { link_udp_receive(jamais, 0, donnees, hote, port, ICI); }), "socket UDP jamais ouvert"));
    std::puts("udp : ok");
}

// --- Plusieurs tâches ------------------------------------------------------------------------------

static void taches()
{
    int32_t port = 0;
    const Listener ecoute = link_tcp_listen(0, "127.0.0.1", port, ICI);
    const Link client = link_tcp_connect("127.0.0.1", port, 2000, ICI);
    Link serveur;
    VERIFIE(!link_accept(ecoute, 2000, serveur, ICI));
    std::string texte;
    {
        // Une tâche lit pendant qu'une autre écrit ; fermer la liaison fait tourner court la lecture en cours.
        bool depasse = true, fin = false;
        std::string recu;
        auto t0 = std::chrono::steady_clock::now();
        Task lecteur("la tâche « lecteur »", [&] {
            VERIFIE(!link_read_line(client, "lf", -1, recu, fin, ICI) && recu == "pendant");
            depasse = link_read_line(client, "lf", -1, recu, fin, ICI);
        });
        wait_ms(40);
        VERIFIE(!link_write_line(serveur, "pendant", "lf", -1, ICI));
        wait_ms(60);
        link_close(client);
        lecteur.join();
        VERIFIE(!depasse && fin && recu.empty());
        VERIFIE(depuis(t0) < 1500);
    }
    {
        // Le jeton d'arrêt d'une tâche fait tourner court son attente : « délai dépassé ».
        const Link c = link_tcp_connect("127.0.0.1", port, 2000, ICI);
        Link s;
        VERIFIE(!link_accept(ecoute, 2000, s, ICI));
        const StopToken arret = StopToken::make("arrêt du banc");
        bool depasse = false, fin = true, client_depasse = false;
        Link jamais;
        auto t0 = std::chrono::steady_clock::now();
        Task lecteur("la tâche « lecteur »", arret, [&] {
            depasse = link_read(c, 10, -1, texte, fin, ICI);
            client_depasse = link_accept(ecoute, -1, jamais, ICI);
        });
        wait_ms(80);
        arret.request();
        lecteur.join();
        VERIFIE(depasse && !fin && client_depasse && depuis(t0) < 1000);
        VERIFIE(link_is_open(c));
        // Deux tâches écrivent : chaque message part entier.
        const std::string un(50000, '1'), deux(50000, '2');
        std::string recu;
        {
            Task e1("la tâche « un »", [&] { for (int k = 0; k < 20; ++k) VERIFIE(!link_write(c, un, -1, ICI)); });
            Task e2("la tâche « deux »", [&] { for (int k = 0; k < 20; ++k) VERIFIE(!link_write(c, deux, -1, ICI)); });
            std::string morceau;
            while (recu.size() < 40u * 50000u && !link_read(s, 1 << 20, 5000, morceau, fin, ICI) && !fin) recu += morceau;
        }
        VERIFIE(recu.size() == 40u * 50000u);
        for (std::size_t k = 0; k < 40; ++k) {
            const std::string bloc = recu.substr(k * 50000, 50000);
            VERIFIE(bloc == un || bloc == deux);
        }
        // Deux tâches demandent : chacune a sa réponse.
        Task repondeur("la tâche « répondeur »", [&] {
            std::string q;
            bool f = false;
            while (!link_read_line(s, "lf", 3000, q, f, ICI) && !f) link_write_line(s, "=" + q, "lf", -1, ICI);
        });
        {
            const auto demande = [&](const std::string& prefixe) {
                for (int k = 0; k < 100; ++k) {
                    std::string r;
                    bool f = false;
                    const std::string q = prefixe + std::to_string(k);
                    VERIFIE(!link_query(c, q, "lf", 5000, r, f, ICI) && r == "=" + q);
                }
            };
            Task d1("la tâche « d1 »", [&] { demande("a"); });
            Task d2("la tâche « d2 »", [&] { demande("b"); });
        }
        link_close(c);
        repondeur.join();
    }
    std::puts("tâches : ok");
}

// --- En arrière-plan -------------------------------------------------------------------------------

static void arriere_plan()
{
    std::string texte, erreur;
    bool fermee = false, depasse = false;
    {
        // La sortie d'un programme, ligne par ligne, dans une file ; la file se ferme quand il a fini.
        const Link p = link_process_start("seq 1 2000", "", false, ICI);
        const Queue<std::string> file = queue_obtain<std::string>(16, "", ICI);   // petite : la réception attend qu'on y lise
        link_receive_to_queue(p, file, "lines", 0, "lf", true, ICI);
        int32_t attendu = 1;
        for (;;) {
            depasse = queue_take(file, texte, -1, true, fermee, ICI);   // sans délai : la réception compte parmi les fils du programme
            if (depasse) break;
            VERIFIE(texte == std::to_string(attendu));
            ++attendu;
        }
        VERIFIE(fermee && attendu == 2001);
        VERIFIE(!link_background_wait(p, "receive", 2000, erreur, ICI) && erreur.empty());
        VERIFIE(!link_background_wait(p, "send", 0, erreur, ICI));   // jamais lancée : finie
        // La réception finie, les blocs lisent de nouveau.
        VERIFIE(!link_read(p, 10, 1000, texte, fermee, ICI) && fermee);
    }
    {
        // Émettre depuis une file, recevoir dans une autre : l'écho de cat.
        const Link cat = link_process_start("cat", "", false, ICI);
        const Queue<std::string> aller = queue_obtain<std::string>(0, "", ICI);
        const Queue<std::string> retour = queue_obtain<std::string>(0, "", ICI);
        link_send_from_queue(cat, aller, "lf", false, ICI);
        link_receive_to_queue(cat, retour, "lines", 0, "lf", true, ICI);
        VERIFIE(contient(echoue([&] { link_receive_to_queue(cat, retour, "lines", 0, "lf", true, ICI); }), "une réception en arrière-plan est déjà en cours"));
        VERIFIE(contient(echoue([&] { link_send_from_queue(cat, aller, "lf", false, ICI); }), "une émission en arrière-plan est déjà en cours"));
        // Lire soi-même pendant ce temps serait se partager ce qui arrive.
        VERIFIE(contient(echoue([&] { link_read(cat, 10, 0, texte, fermee, ICI); }), "sa réception se fait en arrière-plan"));
        VERIFIE(contient(echoue([&] { link_pending(cat, ICI); }), "sa réception se fait en arrière-plan"));
        // Écrire soi-même reste permis : le message part entier, entre deux de la file.
        for (int k = 0; k < 300; ++k) queue_put(aller, "ligne " + std::to_string(k), -1, false, ICI);
        VERIFIE(!link_write_line(cat, "directe", "lf", -1, ICI));
        int32_t vues = 0;
        bool directe = false;
        while (vues < 300) {
            VERIFIE(!queue_take(retour, texte, 5000, true, fermee, ICI));
            if (texte == "directe") {
                directe = true;
                continue;
            }
            VERIFIE(texte == "ligne " + std::to_string(vues));
            ++vues;
        }
        if (!directe) VERIFIE(!queue_take(retour, texte, 5000, true, fermee, ICI) && texte == "directe");
        // L'émission attend la suite : elle n'a pas fini.
        VERIFIE(link_background_wait(cat, "send", 60, erreur, ICI));
        // La file fermée et vidée, l'émission finit ; l'entrée de cat fermée, cat finit, et la réception avec lui.
        queue_close(aller, ICI);
        VERIFIE(!link_background_wait(cat, "send", 3000, erreur, ICI) && erreur.empty());
        VERIFIE(!link_finish(cat, 1000, ICI));
        VERIFIE(!link_background_wait(cat, "receive", 3000, erreur, ICI) && erreur.empty());
        VERIFIE(queue_take(retour, texte, 1000, true, fermee, ICI) && fermee);
    }
    {
        // Des blocs de taille fixe ; ce qui vient comme il vient ; un notificateur pour qui ne veut que le dernier.
        const Link p = link_process_start("printf 'abcdefghij'", "", false, ICI);
        const Queue<std::string> blocs = queue_obtain<std::string>(0, "", ICI);
        link_receive_to_queue(p, blocs, "blocks", 4, "lf", true, ICI);
        VERIFIE(!queue_take(blocs, texte, 3000, true, fermee, ICI) && texte == "abcd");
        VERIFIE(!queue_take(blocs, texte, 3000, true, fermee, ICI) && texte == "efgh");
        VERIFIE(!queue_take(blocs, texte, 3000, true, fermee, ICI) && texte == "ij");   // la fin du flux : ce qui reste
        VERIFIE(queue_take(blocs, texte, 3000, true, fermee, ICI) && fermee);
        const Link q = link_process_start("printf 'tel quel'", "", false, ICI);
        const Queue<std::string> morceaux = queue_obtain<std::string>(0, "", ICI);
        link_receive_to_queue(q, morceaux, "chunks", 0, "lf", true, ICI);
        std::string tout;
        while (!queue_take(morceaux, texte, 3000, true, fermee, ICI)) tout += texte;
        VERIFIE(fermee && tout == "tel quel");
        const Link r = link_process_start("echo un; echo deux; echo dernier; sleep 0.3", "", false, ICI);
        const Notifier<std::string> dernier = notifier_obtain<std::string>("", ICI);
        link_receive_to_notifier(r, dernier, "lines", 0, "lf", ICI);
        VERIFIE(!link_background_wait(r, "receive", 3000, erreur, ICI) && erreur.empty());
        VERIFIE(notifier_latest(dernier, texte, ICI) && texte == "dernier");
        int32_t code = 0;
        VERIFIE(contient(echoue([&] { link_receive_to_queue(r, blocs, "paquets", 0, "lf", true, ICI); }, &code), "découpage « paquets » inconnu") && code == kBadValue);
        VERIFIE(contient(echoue([&] { link_receive_to_queue(r, blocs, "blocks", 0, "lf", true, ICI); }), "« taille » vaut 0"));
        const Queue<std::string> nulle;
        VERIFIE(contient(echoue([&] { link_receive_to_queue(r, nulle, "lines", 0, "lf", true, ICI); }), "file d'attente non créée"));
    }
    {
        // Arrêter la réception : elle finit sans erreur, et rend la lecture aux blocs. Fermer la liaison
        // arrête ce qui s'y fait ; fermer la file aussi.
        int32_t port = 0;
        const Listener ecoute = link_tcp_listen(0, "127.0.0.1", port, ICI);
        const Link c = link_tcp_connect("127.0.0.1", port, 2000, ICI);
        Link s;
        VERIFIE(!link_accept(ecoute, 2000, s, ICI));
        const Queue<std::string> file = queue_obtain<std::string>(0, "", ICI);
        link_receive_to_queue(c, file, "lines", 0, "lf", false, ICI);
        VERIFIE(!link_write_line(s, "avant", "lf", -1, ICI));
        VERIFIE(!queue_take(file, texte, 3000, true, fermee, ICI) && texte == "avant");
        auto t0 = std::chrono::steady_clock::now();
        link_background_stop(c, "receive", ICI);
        VERIFIE(!link_background_wait(c, "receive", 2000, erreur, ICI) && erreur.empty() && depuis(t0) < 500);
        VERIFIE(!link_write_line(s, "après", "lf", -1, ICI));
        VERIFIE(!link_read_line(c, "lf", 2000, texte, fermee, ICI) && texte == "après");
        int32_t n = 0;
        queue_status(file, n, fermee, ICI);
        VERIFIE(n == 0 && !fermee);   // « fermer la file à la fin » n'était pas demandé
        // De nouveau, puis la liaison fermée par le programme : pas d'erreur non plus.
        link_receive_to_queue(c, file, "lines", 0, "lf", true, ICI);
        const Queue<std::string> sortie = queue_obtain<std::string>(0, "", ICI);
        link_send_from_queue(c, sortie, "none", true, ICI);
        queue_put(sortie, "brut", -1, false, ICI);
        VERIFIE(!link_read_exact(s, 4, 2000, texte, fermee, ICI) && texte == "brut");
        link_close(c);
        VERIFIE(!link_background_wait(c, "receive", 2000, erreur, ICI) && erreur.empty());
        VERIFIE(!link_background_wait(c, "send", 2000, erreur, ICI) && erreur.empty());
        queue_status(file, n, fermee, ICI);
        VERIFIE(fermee);
        VERIFIE(contient(echoue([&] { queue_put(sortie, "x", -1, false, ICI); }), "est fermée"));   // qui dépose l'apprend
        // La file fermée par qui la lit : la réception s'arrête là.
        const Link c2 = link_tcp_connect("127.0.0.1", port, 2000, ICI);
        Link s2;
        VERIFIE(!link_accept(ecoute, 2000, s2, ICI));
        const Queue<std::string> f2 = queue_obtain<std::string>(0, "", ICI);
        link_receive_to_queue(c2, f2, "lines", 0, "lf", true, ICI);
        queue_close(f2, ICI);
        VERIFIE(!link_write_line(s2, "pour personne", "lf", -1, ICI));
        VERIFIE(!link_background_wait(c2, "receive", 2000, erreur, ICI) && erreur.empty());
        // L'autre bout disparaît pendant l'émission : elle finit sur une erreur, que l'on peut lire.
        const Link c3 = link_tcp_connect("127.0.0.1", port, 2000, ICI);
        Link s3;
        VERIFIE(!link_accept(ecoute, 2000, s3, ICI));
        const Queue<std::string> f3 = queue_obtain<std::string>(0, "", ICI);
        link_send_from_queue(c3, f3, "lf", false, ICI);
        link_close(s3);
        for (int k = 0; k < 200; ++k) {
            try {
                queue_put(f3, std::string(8192, 'p'), 100, false, ICI);
            } catch (const Error&) {
                break;
            }
            if (!link_background_wait(c3, "send", 5, erreur, ICI)) break;
        }
        VERIFIE(!link_background_wait(c3, "send", 3000, erreur, ICI));
        VERIFIE(contient(erreur, "l'autre bout a fermé") && contient(erreur, "la liaison est fermée"));
    }
    {
        // « Qui attend quoi » : l'émission attend un élément que plus personne ne déposera, et le diagramme
        // attend la fin de l'émission.
        const Link cat = link_process_start("cat", "", false, ICI);
        const Queue<std::string> file = queue_obtain<std::string>(0, "à émettre", ICI);
        link_send_from_queue(cat, file, "lf", false, ICI);
        int32_t code = 0;
        const std::string m = echoue([&] { link_background_wait(cat, "send", -1, erreur, ICI); }, &code);
        VERIFIE(code == kDeadlock);
        VERIFIE(contient(m, "le programme est bloqué"));
        VERIFIE(contient(m, "le diagramme principal attend la fin de l'émission en arrière-plan (le programme « cat »)"));
        VERIFIE(contient(m, "l'émission en arrière-plan (le programme « cat ») attend un élément de la file d'attente « à émettre »"));
        // L'émission a reçu la même erreur : elle a fini, et la dit.
        VERIFIE(!link_background_wait(cat, "send", 2000, erreur, ICI) && contient(erreur, "le programme est bloqué"));
    }
    std::puts("arrière-plan : ok");
}

int main(int argc, char** argv)
{
    init_console();
    const std::string seul = argc > 1 ? argv[1] : "";
    if (seul == "sortie") {
        // Un travail en arrière-plan encore en cours quand le programme finit : il est arrêté, sans attendre
        // ce qu'il attend (ici, la sortie d'un programme qui dort trois secondes).
        const Link p = link_process_start("sleep 3", "", false, ICI);
        const Queue<std::string> file = queue_obtain<std::string>(0, "", ICI);
        link_receive_to_queue(p, file, "lines", 0, "lf", true, ICI);
        wait_ms(50);
        std::puts("sortie : ok");
        return 0;
    }
    if (seul.empty() || seul == "tcp") tcp();
    if (seul.empty() || seul == "pipes") pipes();
    if (seul.empty() || seul == "programmes") programmes();
    if (seul.empty() || seul == "serie") serie();
    if (seul.empty() || seul == "udp") udp();
    if (seul.empty() || seul == "taches") taches();
    if (seul.empty() || seul == "arriere") arriere_plan();
    std::printf("ok (%d vérifications)\n", g_checks.load());
    return 0;
}
