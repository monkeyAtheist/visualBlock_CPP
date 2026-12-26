// fl_ssh.h — SSH dans les programmes générés par Filaire (famille Liaisons, groupe SSH, 0.37) : exécuter une
// commande sur une autre machine, lui parler par une liaison, lui envoyer des fichiers et en reprendre.
// En-tête copié dans build/gen, avec fl_link.h et link_transport.{h,cpp}, quand un VI du projet s'en sert.
//
// Le programme ne parle pas le protocole SSH lui-même : il lance le client OpenSSH du système, ssh et scp,
// sans interpréteur de commandes (chaque réglage est un argument, que rien n'interprète). Windows 10 et 11
// le fournissent (« Client OpenSSH », parmi les fonctionnalités facultatives), comme Linux et macOS. Ce que
// l'utilisateur a réglé pour ssh vaut donc ici : son fichier ~/.ssh/config, ses clés, son agent, ses hôtes
// connus.
//
// La connexion (« Connexion SSH ») ne tient rien d'ouvert : elle dit l'hôte, le compte, et la façon de s'y
// présenter. Chaque bloc qui la reçoit se connecte, fait son travail et se déconnecte.
//
// S'authentifier. Sans mot de passe, ssh se présente avec une clé (celle du fichier donné, sinon celles
// qu'il trouve seul) et ne pose aucune question : si aucune n'est acceptée, c'est une erreur. Avec un mot de
// passe, ssh le demande au programme qu'on lui désigne (SSH_ASKPASS) : c'est ce programme-ci, que ssh
// relance pour l'occasion, et qui le lui rend (ssh_askpass, appelé au tout début de main). Le mot de passe
// passe par l'environnement du seul processus ssh : il n'est écrit ni sur une ligne de commande, ni dans un
// fichier. Il demande OpenSSH 8.4, ou 8.6 sous Windows. Avec une clé et un mot de passe, celui-ci sert aussi
// de phrase secrète à la clé.
//
// La clé de l'hôte. Par défaut, un hôte encore inconnu est accepté et retenu, et un hôte dont la clé a
// changé est refusé (StrictHostKeyChecking=accept-new) ; la propriété permet d'exiger un hôte déjà connu,
// ou de ne rien vérifier.
//
// Les erreurs ont le code −10, celui des liaisons : leur message dit ce qu'on faisait et ce qui s'est passé,
// puis ce qu'en dit ssh, entre parenthèses. Le code de sortie 255 est celui d'une connexion qui échoue.
#pragma once

#include <algorithm>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <exception>
#include <filesystem>
#include <memory>
#include <random>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include "fl_files.h"
#include "fl_link.h"
#include "fl_runtime.h"
#include "link_transport.h"

namespace flrt {

namespace ssh_detail {

constexpr std::size_t kMaxOutput = std::size_t(64) << 20;   // ce qu'une commande distante peut rendre : 64 Mo
constexpr std::size_t kMaxErrors = std::size_t(64) << 10;   // ce que l'on garde de sa sortie d'erreur : 64 Ko
constexpr const char* kMarker = "FILAIRE_SSH_ASKPASS";      // posée dans l'environnement de ssh : ce programme répond
constexpr const char* kSecret = "FILAIRE_SSH_SECRET";       // le mot de passe, pour le seul processus ssh

inline std::string trimmed(const std::string& s)
{
    const std::size_t first = s.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return std::string();
    return s.substr(first, s.find_last_not_of(" \t\r\n") - first + 1);
}

inline bool contains(const std::string& text, const char* what) { return text.find(what) != std::string::npos; }

// La dernière ligne qui dit quelque chose : c'est là que ssh et scp écrivent ce qui les arrête.
inline std::string last_line(const std::string& text)
{
    std::size_t end = text.find_last_not_of(" \t\r\n");
    if (end == std::string::npos) return std::string();
    const std::size_t start = text.find_last_of("\r\n", end);
    return trimmed(text.substr(start == std::string::npos ? 0 : start + 1, end - (start == std::string::npos ? 0 : start + 1) + 1));
}

// Comment installer le client, là où il manque.
inline const char* install_hint()
{
#if defined(_WIN32)
    return "installez le « Client OpenSSH » de Windows (Paramètres, Système, Fonctionnalités facultatives)";
#else
    return "installez le client OpenSSH (le paquet « openssh-client »)";
#endif
}

// Où chercher ssh ou scp : par son nom, que le système cherche comme il cherche une commande ; puis, sous
// Windows, là où le « Client OpenSSH » s'installe, pour un programme lancé sans ce dossier dans son PATH
// (« Sysnative » : ce qu'un programme 32 bits doit écrire pour voir le vrai System32 d'un Windows 64 bits).
inline std::vector<std::string> places(const std::string& program)
{
    std::vector<std::string> found = {program};
#if defined(_WIN32)
    std::string root;
    if (environment_variable(std::string("SystemRoot"), root) && !root.empty())
        for (const char* folder : {"\\System32\\OpenSSH\\", "\\Sysnative\\OpenSSH\\"}) found.push_back(root + folder + program + ".exe");
#endif
    return found;
}

// Lance ssh ou scp, du premier endroit où il se trouve. Lève Missing s'il n'est nulle part.
inline std::unique_ptr<fl::link::Stream> start(fl::link::ProcessSettings p)
{
    const std::vector<std::string> names = places(p.program);
    for (std::size_t k = 0;; ++k) {
        p.program = names[k];
        try {
            const Guard guard(Lock::System);   // le programme lancé reçoit l'environnement : personne ne le modifie pendant ce temps
            return fl::link::startProcess(p);
        } catch (const fl::link::Missing&) {
            if (k + 1 == names.size()) throw;
        }
    }
}

// Ce que le client OpenSSH de la machine dit de lui.
struct Client {
    bool found = false;
    std::string version;        // « OpenSSH_9.6p1 Ubuntu-3ubuntu13.5, OpenSSL 3.0.13 30 Jan 2024 »
    int major = 0, minor = 0;   // 9 et 6 ; 0 et 0 si la version ne se lit pas
};

// « OpenSSH_9.6p1 … » et « OpenSSH_for_Windows_8.6p1, LibreSSL 3.4.3 » donnent 9.6 et 8.6.
inline void parse_version(Client& c)
{
    std::size_t at = c.version.find("OpenSSH_");
    if (at == std::string::npos) return;
    at += 8;
    if (c.version.compare(at, 12, "for_Windows_") == 0) at += 12;
    int numbers[2] = {0, 0};
    for (int k = 0; k < 2; ++k) {
        std::size_t digits = 0;
        while (at < c.version.size() && c.version[at] >= '0' && c.version[at] <= '9' && digits < 4) {
            numbers[k] = numbers[k] * 10 + (c.version[at] - '0');
            ++at;
            ++digits;
        }
        if (digits == 0) return;
        if (k == 0) {
            if (at >= c.version.size() || c.version[at] != '.') return;
            ++at;
        }
    }
    c.major = numbers[0];
    c.minor = numbers[1];
}

// Lance « ssh -V », qui écrit sa version sur sa sortie d'erreur.
inline Client probe()
{
    Client c;
    fl::link::ProcessSettings p;
    p.program = "ssh";
    p.arguments = {"-V"};
    p.mergeErrors = true;
    try {
        const std::unique_ptr<fl::link::Stream> stream = start(p);
        stream->finish();
        std::string text;
        char buffer[512];
        bool closed = false;
        const auto end = std::chrono::steady_clock::now() + std::chrono::seconds(10);
        while (!closed && text.size() < 4096 && std::chrono::steady_clock::now() < end) text.append(buffer, stream->receive(buffer, sizeof buffer, 200, closed));
        int code = 0;
        if (!stream->exited(2000, code)) stream->terminate();
        c.found = true;
        const std::size_t line = text.find_first_of("\r\n");
        c.version = trimmed(line == std::string::npos ? text : text.substr(0, line));
        parse_version(c);
    } catch (const fl::link::Failure&) {
        // Introuvable, ou impossible à lancer : found reste faux.
    }
    return c;
}

// Le client de la machine, interrogé une fois par exécution.
inline const Client& client()
{
    static const Client found = probe();
    return found;
}

// Un nom que ssh reçoit en argument : ni vide, ni espace, ni caractère de contrôle, ni tiret en tête (ssh y
// lirait une option).
inline bool plain(const std::string& s)
{
    if (s.empty() || s[0] == '-') return false;
    for (const char ch : s)
        if (static_cast<unsigned char>(ch) <= 0x20 || ch == 0x7F) return false;
    return true;
}

inline bool host_name(const std::string& s)
{
    if (!plain(s)) return false;
    for (const char ch : s) {
        const bool letter = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9');
        if (!letter && ch != '.' && ch != '-' && ch != '_' && ch != ':' && ch != '%') return false;
    }
    return true;
}

// La connexion d'un bloc qui s'en sert : elle doit avoir été créée.
inline const SshTarget& target_of(const Ssh& ssh, const char* where)
{
    if (!ssh.target) throw Error(kLinkError, "connexion SSH jamais créée : câblez la sortie de « Connexion SSH »", where ? where : "");
    return *ssh.target;
}

// « pi@192.168.1.20 », « 192.168.1.20, port 2222 » : pour les messages.
inline std::string shown(const SshTarget& t)
{
    return (t.user.empty() ? std::string() : t.user + "@") + t.host + (t.port == 22 ? std::string() : ", port " + std::to_string(t.port));
}

// Ce que ssh et scp reçoivent pour cette connexion.
struct Launch {
    std::vector<std::string> options;
    std::vector<std::pair<std::string, std::string>> environment;
};

inline Launch launch_of(const SshTarget& t, const char* where)
{
    Launch l;
    const bool secret = !t.password.empty();
    const auto option = [&](const std::string& text) {
        l.options.push_back("-o");
        l.options.push_back(text);
    };
    // Le port 22 et un nom d'utilisateur vide ne sont pas dits : ssh garde ce que ~/.ssh/config prévoit pour cet hôte.
    if (t.port != 22) option("Port=" + std::to_string(t.port));
    if (!t.user.empty()) option("User=" + t.user);
    option(std::string("BatchMode=") + (secret ? "no" : "yes"));   // sans mot de passe à donner, ssh ne pose aucune question
    option("StrictHostKeyChecking=" + t.hostKey);
    option("ConnectTimeout=" + std::to_string(t.connectMs <= 0 ? 10 : (t.connectMs + 999) / 1000));
    option("ServerAliveInterval=15");   // un hôte qui ne répond plus est abandonné en trois quarts de minute
    option("ServerAliveCountMax=3");
    option("LogLevel=ERROR");           // ni bannière ni « Permanently added… » : les erreurs seulement
    if (!t.key.empty()) {
        // Un chemin qui commence par « ~ » est celui du dossier personnel : ssh le résout lui-même.
        std::error_code ec;
        if (t.key[0] != '~' && !std::filesystem::is_regular_file(to_path(t.key), ec))
            throw Error(kFileError, "clé SSH introuvable : « " + t.key + " » (le fichier de la clé privée, sans « .pub »)", where ? where : "");
        l.options.push_back("-i");
        l.options.push_back(t.key);
        option("IdentitiesOnly=yes");
    }
    if (secret) {
        const Client& c = client();
#if defined(_WIN32)
        const int needed = 6;
#else
        const int needed = 4;
#endif
        if (c.found && c.major > 0 && (c.major < 8 || (c.major == 8 && c.minor < needed)))
            throw Error(kLinkError,
                        "un mot de passe demande OpenSSH 8." + std::to_string(needed) + " ou plus récent, et cette machine a « " + c.version +
                            " » : servez-vous d'une clé (entrée « clé »), ou mettez OpenSSH à jour",
                        where ? where : "");
        option("NumberOfPasswordPrompts=1");
        if (t.key.empty()) {
            option("PreferredAuthentications=password,keyboard-interactive");
            option("PubkeyAuthentication=no");
        }
        l.environment.emplace_back("SSH_ASKPASS", from_path(executable_path(where)));
        l.environment.emplace_back("SSH_ASKPASS_REQUIRE", "force");
        l.environment.emplace_back(kMarker, "1");
        l.environment.emplace_back(kSecret, t.password);
    }
    return l;
}

// Le fichier où ssh écrit ses erreurs le temps d'un bloc : dans le dossier temporaire, sous un nom tiré au sort.
inline std::filesystem::path errors_file()
{
    std::error_code ec;
    std::filesystem::path folder = std::filesystem::temp_directory_path(ec);
    if (ec) folder = std::filesystem::path(".");
    // Deux tirages : celui du programme, et celui du système, que personne d'autre ne peut deviner (s'il en a un).
    std::string name = "filaire-ssh-";
    for (int k = 0; k < 16; ++k) name += "0123456789abcdef"[static_cast<unsigned>(random01() * 16.0) & 15u];
    try {
        std::random_device system;
        for (int k = 0; k < 16; ++k) name += "0123456789abcdef"[system() & 15u];
    } catch (const std::exception&) {
        // pas de source d'aléa sur cette machine : le premier tirage suffit à ne pas se marcher dessus
    }
    return folder / (name + ".txt");
}

inline std::string file_start(const std::filesystem::path& path, std::size_t most)
{
    std::string text;
    if (std::FILE* f = open_file(path, "rb")) {
        char buffer[4096];
        std::size_t n = 0;
        while (text.size() < most && (n = std::fread(buffer, 1, sizeof buffer, f)) > 0) text.append(buffer, n);
        std::fclose(f);
    }
    return text;
}

// Ce qu'a donné un lancement mené à son terme.
struct Outcome {
    int code = -1;          // le code de sortie ; −1 si le programme n'a pas fini de lui-même
    std::string out, err;   // sa sortie, et sa sortie d'erreur
    bool late = false;      // le délai a passé : il a été arrêté
    bool stopped = false;   // la tâche est priée de s'arrêter : de même
};

// Lance ssh ou scp, lui donne son entrée, lit sa sortie jusqu'au bout et attend sa fin, au plus timeout_ms.
// what : « d'exécuter « uname -a » sur pi@192.168.1.20 », pour les messages (« impossible d'exécuter… »).
inline Outcome run(const char* program, std::vector<std::string> arguments, const Launch& launch, const std::string& input, int32_t timeout_ms,
                   const std::string& what, const char* where)
{
    Outcome o;
    // Dans une tâche déjà priée de s'arrêter, rien ne part.
    if (stop_requested()) {
        o.stopped = true;
        return o;
    }
    fl::link::ProcessSettings p;
    p.program = program;
    p.arguments = std::move(arguments);
    p.environment = launch.environment;
    const std::filesystem::path errors = errors_file();
    p.errorsPath = from_path(errors);
    // Le fichier des erreurs ne reste pas, quoi qu'il arrive.
    struct Cleanup {
        const std::filesystem::path& path;
        ~Cleanup()
        {
            std::error_code ignored;
            std::filesystem::remove(path, ignored);
        }
    } cleanup{errors};

    std::unique_ptr<fl::link::Stream> stream;
    try {
        stream = start(p);
    } catch (const fl::link::Missing&) {
        throw Error(kLinkError, "impossible " + what + " : « " + program + " » est introuvable sur cette machine ; " + install_hint(),
                    where ? where : "");
    } catch (const fl::link::Failure& e) {
        throw Error(kLinkError, "impossible " + what + " : " + e.what(), where ? where : "");
    }
    // Quoi qu'il arrive ensuite, il ne reste pas derrière nous : arrêté poliment, puis sans attendre son accord.
    struct Stopper {
        fl::link::Stream* running;
        void stop() noexcept
        {
            if (!running) return;
            try {
                int ignored = 0;
                running->terminate();
                if (!running->exited(2000, ignored)) {
                    running->terminate();
                    running->exited(2000, ignored);
                }
            } catch (...) {
                // il a fini entre-temps, ou le système ne veut pas : rien de plus à faire
            }
            running = nullptr;
        }
        ~Stopper() { stop(); }
    } stopper{stream.get()};

    const link_detail::Deadline deadline(timeout_ms);
    std::size_t sent = 0;
    bool finished = false;   // son entrée est fermée
    char buffer[16384];
    try {
        for (;;) {
            if (!finished) {
                // Son entrée part par morceaux, entre deux lectures : il peut écrire pendant qu'il lit.
                try {
                    if (sent < input.size()) sent += stream->send(input.data() + sent, (std::min)(input.size() - sent, std::size_t(65536)), 0);
                } catch (const fl::link::Failure&) {
                    sent = input.size();   // il ne lit plus : il a fini, ou n'a que faire de son entrée
                }
                if (sent >= input.size()) {
                    stream->finish();
                    finished = true;
                }
            }
            const int left = deadline.left();
            if (stop_requested()) o.stopped = true;
            else if (left == 0) o.late = true;
            if (o.stopped || o.late) break;
            const int wait = finished ? link_detail::slice(left) : 2;
            bool closed = false;
            const std::size_t n = stream->receive(buffer, sizeof buffer, wait, closed);
            if (o.out.size() + n > kMaxOutput)
                throw Error(kLinkError, "impossible " + what + " : la sortie dépasse 64 Mo ; écrivez-la dans un fichier distant, puis reprenez-le par « Récupérer un fichier (SCP) »",
                            where ? where : "");
            o.out.append(buffer, n);
            if (closed) break;
        }
        // Sa sortie est fermée : il finit.
        while (!o.stopped && !o.late) {
            if (stream->exited(link_detail::slice(deadline.left()), o.code)) {
                stopper.running = nullptr;   // fini de lui-même
                break;
            }
            if (stop_requested()) o.stopped = true;
            else if (deadline.left() == 0) o.late = true;
        }
    } catch (const fl::link::Failure& e) {
        throw Error(kLinkError, "impossible " + what + " : " + e.what(), where ? where : "");
    }
    if (o.stopped || o.late) {
        o.code = -1;
        stopper.stop();
    }
    o.err = file_start(errors, kMaxErrors);
    return o;
}

// Ce qui a fait échouer ssh ou scp, d'après ce qu'il a écrit. Ses messages sont en anglais, et les mêmes
// sur tous les systèmes : on y reconnaît les causes courantes, et sa dernière ligne suit entre parenthèses.
inline std::string cause(const SshTarget& t, const std::string& errors)
{
    const std::string host = t.host + (t.port == 22 ? std::string() : ":" + std::to_string(t.port));
    std::string said;
    if (contains(errors, "Could not resolve hostname")) said = "hôte introuvable : « " + t.host + " » n'est ni une adresse, ni un nom que le réseau connaît";
    else if (contains(errors, "REMOTE HOST IDENTIFICATION HAS CHANGED"))
        said = "la clé de " + t.host + " n'est plus celle que cette machine connaît : si l'hôte a été réinstallé, oubliez l'ancienne par « ssh-keygen -R " + t.host + " »";
    else if (contains(errors, "Host key verification failed") || contains(errors, "host key is known"))
        said = t.host + " n'est pas un hôte connu de cette machine, et la propriété « Clé de l'hôte » n'accepte que ceux-là";
    else if (contains(errors, "Connection refused")) said = "connexion refusée par " + host + " : rien n'y écoute, le serveur SSH n'y est peut-être pas lancé";
    else if (contains(errors, "timed out")) said = "pas de réponse de " + host;
    else if (contains(errors, "No route to host") || contains(errors, "Network is unreachable")) said = t.host + " est injoignable depuis ce réseau";
    else if (contains(errors, "UNPROTECTED PRIVATE KEY FILE") || contains(errors, "bad permissions"))
        said = (t.key.empty() ? std::string("une de vos clés") : "la clé « " + t.key + " »") + " est lisible par d'autres comptes, et ssh la refuse : réservez-la au vôtre";
    else if (contains(errors, "Too many authentication failures")) said = t.host + " a refusé trop d'essais : donnez la clé à employer, par l'entrée « clé »";
    else if (contains(errors, "Permission denied (") || contains(errors, "Permission denied, please try again"))
        // « Permission denied (publickey,password). » : l'hôte n'a voulu d'aucune des façons de se présenter.
        said = !t.password.empty() ? "identifiants refusés par " + t.host + " : le nom d'utilisateur, ou le mot de passe"
                                   : t.host + " n'accepte aucune des clés présentées : la clé publique doit figurer dans le fichier ~/.ssh/authorized_keys du compte";
    else if (contains(errors, "No such file or directory")) said = "fichier ou dossier introuvable";
    else if (contains(errors, "Permission denied")) said = "accès refusé : le compte n'a pas le droit de lire ou d'écrire là";
    else if (contains(errors, "Connection closed") || contains(errors, "Connection reset")) said = t.host + " a fermé la connexion";
    const std::string line = decoded_text(last_line(errors));
    if (said.empty()) return line.empty() ? std::string("la connexion a échoué sans que ssh dise pourquoi (ou bien la commande a rendu le code 255, qui est le sien)") : line;
    return line.empty() ? said : said + " (" + line + ")";
}

// « 30 s », « 1500 ms » : un délai, pour un message.
inline std::string duration(int32_t ms) { return ms % 1000 == 0 ? std::to_string(ms / 1000) + " s" : std::to_string(ms) + " ms"; }

// Lève l'erreur d'un lancement qui n'a pas abouti : le délai passé, la connexion qui échoue (le code 255),
// ou, si any_failure, tout code de sortie autre que 0.
inline void check(const Outcome& o, const SshTarget& t, const std::string& what, int32_t timeout_ms, bool any_failure, const char* where)
{
    if (o.late) throw Error(kLinkError, "impossible " + what + " : pas fini dans le délai (" + duration(timeout_ms) + "), et arrêté", where ? where : "");
    if (o.code == 255 || (any_failure && o.code != 0))
        throw Error(kLinkError, "impossible " + what + " : " + cause(t, o.err), where ? where : "");
}

}  // namespace ssh_detail

// ----------------------------------------------------------------------------------------
// La connexion
// ----------------------------------------------------------------------------------------

// « Connexion SSH ». host : un nom ou une adresse, ou « utilisateur@hôte » si user est vide. key : le
// fichier d'une clé privée, ou rien. password : le mot de passe du compte (ou la phrase secrète de la clé),
// ou rien. hostkey : accept-new, yes, no. Rien n'est envoyé : la connexion se fait dans les blocs qui s'en servent.
inline Ssh ssh_connection(const std::string& host, const std::string& user, const std::string& password, const std::string& key, int32_t port,
                          const std::string& hostkey, int32_t timeout_ms, const char* where)
{
    auto t = std::make_shared<SshTarget>();
    t->host = ssh_detail::trimmed(host);
    t->user = ssh_detail::trimmed(user);
    const std::size_t at = t->host.rfind('@');
    if (at != std::string::npos) {
        if (!t->user.empty())
            throw Error(kBadValue, "deux noms d'utilisateur : « " + t->user + " », et celui de « " + t->host + " » ; gardez l'un des deux", where ? where : "");
        t->user = t->host.substr(0, at);
        t->host.erase(0, at + 1);
    }
    if (t->host.size() > 2 && t->host.front() == '[' && t->host.back() == ']') t->host = t->host.substr(1, t->host.size() - 2);   // une adresse IPv6 entre crochets
    if (t->host.empty()) throw Error(kBadValue, "l'hôte de la connexion SSH est vide : un nom, ou une adresse (« 192.168.1.20 »)", where ? where : "");
    if (!ssh_detail::host_name(t->host))
        throw Error(kBadValue, "hôte SSH incorrect : « " + t->host + " » (un nom ou une adresse, sans espace ni accent ; le port se règle dans les propriétés)",
                    where ? where : "");
    // Le nom passe à ssh comme un réglage (« User=… »), qu'il lit à la façon d'une ligne de son fichier de configuration :
    // ni guillemet ni « # », qui y ont un sens.
    if (!t->user.empty() && (!ssh_detail::plain(t->user) || t->user.find_first_of("\"'#") != std::string::npos))
        throw Error(kBadValue, "nom d'utilisateur incorrect : « " + t->user + " » (sans espace, guillemet ni « # », et sans tiret en tête)", where ? where : "");
    if (port < 1 || port > 65535) throw Error(kBadValue, "le port " + std::to_string(port) + " n'existe pas (de 1 à 65535 ; 22 d'ordinaire pour SSH)", where ? where : "");
    if (hostkey != "accept-new" && hostkey != "yes" && hostkey != "no")
        throw Error(kBadValue, "réglage inconnu pour la clé de l'hôte : « " + hostkey + " » (accept-new, yes ou no)", where ? where : "");
    if (timeout_ms < 1) throw Error(kBadValue, "délai de connexion de " + std::to_string(timeout_ms) + " ms : au moins 1 ms", where ? where : "");
    if (password.find_first_of(std::string("\r\n\0", 3)) != std::string::npos)
        throw Error(kBadValue, "un mot de passe ne contient ni fin de ligne ni caractère nul", where ? where : "");
    t->port = port;
    t->key = ssh_detail::trimmed(key);
    t->password = password;
    t->hostKey = hostkey;
    t->connectMs = timeout_ms;
    Ssh ssh;
    ssh.target = std::move(t);
    return ssh;
}

// « SSH disponible ? » : le client de cette machine, et ce qu'il dit de sa version.
inline bool ssh_available(std::string& version)
{
    const ssh_detail::Client& c = ssh_detail::client();
    version = c.version;
    return c.found;
}

// ----------------------------------------------------------------------------------------
// Les commandes
// ----------------------------------------------------------------------------------------

// « Exécuter à distance » : lance la commande sur l'hôte, lui donne input sur son entrée, et attend sa fin.
// Rend ce qu'elle a écrit, sans les fins de ligne de la fin ; errors reçoit sa sortie d'erreur, code son
// code de sortie. strict : un code de sortie autre que 0 lève une erreur. Dans une tâche priée de
// s'arrêter : la commande est abandonnée sans erreur, et code vaut −1.
inline std::string ssh_run(const Ssh& ssh, const std::string& command, const std::string& input, bool strict, int32_t timeout_ms, std::string& errors,
                           int32_t& code, const char* where)
{
    errors.clear();
    code = -1;
    const SshTarget& t = ssh_detail::target_of(ssh, where);
    const std::string order = ssh_detail::trimmed(command);
    if (order.empty()) throw Error(kBadValue, "la commande à exécuter à distance est vide", where ? where : "");
    if (order[0] == '-') throw Error(kBadValue, "une commande ne commence pas par un tiret : ssh y lirait une de ses options (« " + order + " »)", where ? where : "");
    if (order.find('\0') != std::string::npos) throw Error(kBadValue, "une commande ne contient pas de caractère nul", where ? where : "");
    if (timeout_ms == 0 || timeout_ms < -1) throw Error(kBadValue, "délai de " + std::to_string(timeout_ms) + " ms : au moins 1 ms, ou −1 pour ne pas en fixer", where ? where : "");
    const ssh_detail::Launch launch = ssh_detail::launch_of(t, where);
    std::vector<std::string> arguments = {"-T"};
    arguments.insert(arguments.end(), launch.options.begin(), launch.options.end());
    arguments.push_back(t.host);
    arguments.push_back(order);
    const std::string what = "d'exécuter « " + order + " » sur " + ssh_detail::shown(t);
    ssh_detail::Outcome o = ssh_detail::run("ssh", std::move(arguments), launch, input, timeout_ms, what, where);
    if (o.stopped) return std::string();
    ssh_detail::check(o, t, what, timeout_ms, false, where);
    errors = std::move(o.err);   // telle quelle, comme la sortie : c'est la commande qui choisit son encodage
    while (!errors.empty() && (errors.back() == '\n' || errors.back() == '\r')) errors.pop_back();
    code = static_cast<int32_t>(o.code);
    if (strict && o.code != 0) {
        const std::string line = decoded_text(ssh_detail::last_line(errors));
        throw Error(kLinkError, "la commande « " + order + " » a fini sur " + ssh_detail::shown(t) + " avec le code " + std::to_string(o.code) + (line.empty() ? std::string() : " : " + line),
                    where ? where : "");
    }
    while (!o.out.empty() && (o.out.back() == '\n' || o.out.back() == '\r')) o.out.pop_back();
    return std::move(o.out);
}

// « Ouvrir une liaison SSH » : lance la commande sur l'hôte (ou, sans commande, l'interpréteur du compte) et
// rend une liaison vers son entrée et sa sortie : « Écrire une ligne », « Lire une ligne » et « Demander »
// lui parlent, « Attendre la fin du programme » rend son code de sortie (255 si la connexion a échoué),
// « Fermer la liaison » la quitte. Sa sortie d'erreur va à la console, ou rejoint sa sortie.
inline Link ssh_open(const Ssh& ssh, const std::string& command, bool merge, const char* where)
{
    const SshTarget& t = ssh_detail::target_of(ssh, where);
    const std::string order = ssh_detail::trimmed(command);
    if (!order.empty() && order[0] == '-')
        throw Error(kBadValue, "une commande ne commence pas par un tiret : ssh y lirait une de ses options (« " + order + " »)", where ? where : "");
    if (order.find('\0') != std::string::npos) throw Error(kBadValue, "une commande ne contient pas de caractère nul", where ? where : "");
    const ssh_detail::Launch launch = ssh_detail::launch_of(t, where);
    fl::link::ProcessSettings p;
    p.program = "ssh";
    p.arguments = {"-T"};
    p.arguments.insert(p.arguments.end(), launch.options.begin(), launch.options.end());
    p.arguments.push_back(t.host);
    if (!order.empty()) p.arguments.push_back(order);
    p.environment = launch.environment;
    p.mergeErrors = merge;
    try {
        Link link = link_detail::make_link(ssh_detail::start(p), "session SSH");
        link.state->name = "la session SSH vers " + ssh_detail::shown(t);
        return link;
    } catch (const fl::link::Missing&) {
        throw Error(kLinkError, std::string("impossible d'ouvrir une liaison SSH vers ") + ssh_detail::shown(t) + " : « ssh » est introuvable sur cette machine ; " + ssh_detail::install_hint(),
                    where ? where : "");
    } catch (const fl::link::Failure& e) {
        throw Error(kLinkError, "impossible d'ouvrir une liaison SSH vers " + ssh_detail::shown(t) + " : " + e.what(), where ? where : "");
    }
}

// ----------------------------------------------------------------------------------------
// Les fichiers
// ----------------------------------------------------------------------------------------

namespace ssh_detail {

// « hôte:chemin », comme scp l'attend ; une adresse IPv6 entre crochets.
inline std::string remote_path(const SshTarget& t, const std::string& path)
{
    return (t.host.find(':') != std::string::npos ? "[" + t.host + "]" : t.host) + ":" + path;
}

// Un chemin d'ici, tel que scp ne le prenne pas pour « hôte:chemin » : un nom relatif qui a un « : » avant
// toute barre reçoit « ./ » devant lui.
inline std::string local_path(const std::string& path)
{
    const std::size_t colon = path.find(':');
    if (colon == std::string::npos) return path;
    const std::size_t slash = path.find_first_of("/\\");
    if (slash != std::string::npos && slash < colon) return path;
#if defined(_WIN32)
    if (colon == 1) return path;   // « C:\… » : une lettre de lecteur, que le scp de Windows connaît
#endif
    return "./" + path;
}

inline std::string checked_path(const std::string& given, const char* which, const char* where)
{
    const std::string path = trimmed(given);
    if (path.empty()) throw Error(kBadValue, std::string("le chemin ") + which + " est vide", where ? where : "");
    if (path.find('\0') != std::string::npos || path.find_first_of("\r\n") != std::string::npos)
        throw Error(kBadValue, std::string("le chemin ") + which + " contient une fin de ligne", where ? where : "");
    return path;
}

inline Outcome copy(const SshTarget& t, const std::string& from, const std::string& to, bool recursive, int32_t timeout_ms, const std::string& what, const char* where)
{
    if (timeout_ms == 0 || timeout_ms < -1) throw Error(kBadValue, "délai de " + std::to_string(timeout_ms) + " ms : au moins 1 ms, ou −1 pour ne pas en fixer", where ? where : "");
    const Launch launch = launch_of(t, where);
    std::vector<std::string> arguments = launch.options;
    if (recursive) arguments.push_back("-r");
    arguments.push_back("--");   // ce qui suit est un chemin, même s'il commence par un tiret
    arguments.push_back(from);
    arguments.push_back(to);
    Outcome o = run("scp", std::move(arguments), launch, std::string(), timeout_ms, what, where);
    if (!o.stopped) check(o, t, what, timeout_ms, true, where);
    return o;
}

}  // namespace ssh_detail

// « Envoyer un fichier (SCP) » : copie un fichier de cette machine vers l'hôte (ou un dossier et son contenu,
// si recursive). remote : le chemin d'arrivée, sur l'hôte ; relatif, il part du dossier du compte.
inline void ssh_upload(const Ssh& ssh, const std::string& local, const std::string& remote, bool recursive, int32_t timeout_ms, const char* where)
{
    const SshTarget& t = ssh_detail::target_of(ssh, where);
    const std::string from = ssh_detail::checked_path(local, "du fichier à envoyer", where);
    const std::string to = ssh_detail::checked_path(remote, "d'arrivée, sur l'hôte,", where);
    std::error_code ec;
    const std::filesystem::path source = to_path(from);
    if (!std::filesystem::exists(source, ec)) throw Error(kFileError, "fichier à envoyer introuvable : « " + from + " »", where ? where : "");
    if (std::filesystem::is_directory(source, ec) && !recursive)
        throw Error(kFileError, "« " + from + " » est un dossier : cochez la propriété « Un dossier, avec son contenu » pour l'envoyer", where ? where : "");
    ssh_detail::copy(t, ssh_detail::local_path(from), ssh_detail::remote_path(t, to), recursive, timeout_ms, "d'envoyer « " + from + " » à " + ssh_detail::shown(t), where);
}

// « Récupérer un fichier (SCP) » : copie un fichier de l'hôte vers cette machine. local : le fichier à
// écrire, ou un dossier existant, où il garde son nom. Rend le chemin du fichier écrit ; vide si la tâche a
// été priée de s'arrêter.
inline std::string ssh_download(const Ssh& ssh, const std::string& remote, const std::string& local, bool recursive, int32_t timeout_ms, const char* where)
{
    const SshTarget& t = ssh_detail::target_of(ssh, where);
    const std::string from = ssh_detail::checked_path(remote, "du fichier à prendre, sur l'hôte,", where);
    const std::string to = ssh_detail::checked_path(local, "où écrire le fichier", where);
    std::error_code ec;
    std::filesystem::path target = to_path(to);
    const bool into = std::filesystem::is_directory(target, ec);
    if (!into && !target.parent_path().empty() && !std::filesystem::is_directory(target.parent_path(), ec))
        throw Error(kFileError, "le dossier où écrire « " + to + " » n'existe pas", where ? where : "");
    const ssh_detail::Outcome o =
        ssh_detail::copy(t, ssh_detail::remote_path(t, from), ssh_detail::local_path(to), recursive, timeout_ms, "de prendre « " + from + " » sur " + ssh_detail::shown(t), where);
    if (o.stopped) return std::string();
    if (into) {
        // Dans un dossier, le fichier garde le nom qu'il a sur l'hôte : ce qui suit sa dernière barre.
        std::string name = from;
        while (name.size() > 1 && (name.back() == '/' || name.back() == '\\')) name.pop_back();
        const std::size_t slash = name.find_last_of("/\\");
        if (slash != std::string::npos) name.erase(0, slash + 1);
        target /= to_path(name);
    }
    return from_path(target);
}

// ----------------------------------------------------------------------------------------
// Le mot de passe
// ----------------------------------------------------------------------------------------

// Appelée au tout début de main. Quand ssh relance ce programme pour lui demander le mot de passe (sa
// question est le seul argument), l'écrit et rend 0 : main finit là. Une question par oui ou par non (une
// clé d'hôte à accepter) n'a pas de réponse ici : rend 1, et ssh renonce. Rend −1 dans tous les autres
// cas : le programme s'exécute comme d'habitude.
inline int ssh_askpass(int argc, char** argv)
{
    // L'environnement se lit comme le fait « Variable d'environnement » : en UTF-8, sous Windows aussi.
    std::string marker, secret, kind;
    if (argc != 2 || !environment_variable(std::string(ssh_detail::kMarker), marker)) return -1;
    const bool known = environment_variable(std::string(ssh_detail::kSecret), secret);
    // ssh dit aussi ce qu'il attend (SSH_ASKPASS_PROMPT) : « confirm » pour un accord, « none » pour un simple avis.
    environment_variable(std::string("SSH_ASKPASS_PROMPT"), kind);
    const std::string question = argv[1] ? argv[1] : "";
    if (kind == "none") return 0;
    if (!known || kind == "confirm" || question.find("yes/no") != std::string::npos) return 1;
    std::fputs(secret.c_str(), stdout);
    std::fputc('\n', stdout);
    std::fflush(stdout);
    return 0;
}

}  // namespace flrt
