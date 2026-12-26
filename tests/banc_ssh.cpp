// banc_ssh.cpp — SSH (fl_ssh.h), au plus près : les fonctions des blocs, appelées directement, contre le faux
// client OpenSSH des essais (tests/faux_ssh.py), que tests/test_ssh_banc.py met en tête de PATH.
//
// Le banc commence comme un programme généré, par ssh_askpass : le faux ssh le relance donc, comme le vrai, pour
// lui demander le mot de passe.
//
//   banc_ssh <scène> <dossier de travail>      scènes : base, hotes, motdepasse, ancien, absent, liaison, fichiers
#include "fl_ssh.h"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>

using namespace flrt;

static int g_checks = 0;
#define VERIFIE(c)                                                 \
    do {                                                           \
        ++g_checks;                                                \
        if (!(c)) {                                                \
            std::printf("échec ligne %d : %s\n", __LINE__, #c);    \
            return 1;                                              \
        }                                                          \
    } while (0)

static const char* const ICI = "banc";

// Le message de l'erreur que lève f ; « (rien) » si elle n'en lève pas.
template <typename F>
static std::string echoue(F f, int32_t* code = nullptr)
{
    if (code) *code = 0;
    try {
        f();
    } catch (const Error& e) {
        if (code) *code = e.code;
        return e.message;
    }
    return "(rien)";
}

static bool dit(const std::string& text, const std::string& what) { return text.find(what) != std::string::npos; }

static std::string contenu(const std::string& path)
{
    std::ifstream f(path, std::ios::binary);
    std::ostringstream s;
    s << f.rdbuf();
    return f ? s.str() : std::string("(illisible)");
}

static void ecrit(const std::string& path, const std::string& text)
{
    std::ofstream f(path, std::ios::binary);
    f << text;
}

// Les lignes d'une liaison jusqu'à sa fermeture : « a|b| ». Les blocs des liaisons rendent vrai quand le délai passe.
static std::string lignes(const Link& l)
{
    std::string all, line;
    for (;;) {
        bool closed = false;
        if (link_read_line(l, "lf", 5000, line, closed, ICI)) return all + "(délai)";
        if (closed) return line.empty() ? all : all + line + "(sans fin de ligne)";
        all += line + "|";
    }
}

static double depuis(std::chrono::steady_clock::time_point t0) { return std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count(); }

// Exécute une commande et rend sa sortie ; erreurs et code restent dans ces deux-là.
static std::string g_errors;
static int32_t g_code = 0;
static std::string lance(const Ssh& ssh, const std::string& command, const std::string& input = "", bool strict = false, int32_t ms = 30000)
{
    g_errors = "(intact)";
    g_code = -99;
    return ssh_run(ssh, command, input, strict, ms, g_errors, g_code, ICI);
}

// ------------------------------------------------------------------------------------------------
// La connexion, et les commandes avec une clé
// ------------------------------------------------------------------------------------------------
static int base(const std::string& dir)
{
    const std::string cle = dir + "/cle";
    std::string version = "(intact)";
    VERIFIE(ssh_available(version) && version.rfind("OpenSSH_9.6p1", 0) == 0);

    // Ce qu'une connexion refuse : rien n'est lancé, tout est dit avant.
    int32_t code = 0;
    const auto connexion = [](const std::string& host, const std::string& user = "", const std::string& password = "", const std::string& key = "",
                              int32_t port = 22, const std::string& hostkey = "accept-new", int32_t ms = 10000) {
        return ssh_connection(host, user, password, key, port, hostkey, ms, ICI);
    };
    VERIFIE(dit(echoue([&] { connexion(""); }, &code), "l'hôte de la connexion SSH est vide") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("  \t"); }, &code), "est vide") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("-oProxyCommand=calc"); }, &code), "hôte SSH incorrect") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("ho te.test"); }, &code), "hôte SSH incorrect") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hôte.test"); }, &code), "hôte SSH incorrect") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hote.test;rm"); }, &code), "hôte SSH incorrect") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("pi@"); }, &code), "est vide") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hote.test", "p i"); }, &code), "nom d'utilisateur incorrect") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hote.test", "-lroot"); }, &code), "nom d'utilisateur incorrect") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("-x@hote.test"); }, &code), "nom d'utilisateur incorrect") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hote.test", "pi\"x"); }, &code), "nom d'utilisateur incorrect") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hote.test", "pi#x"); }, &code), "nom d'utilisateur incorrect") && code == kBadValue);
    VERIFIE(connexion("hote.test", "BANC\\jean").target->user == "BANC\\jean");   // un compte de domaine Windows
    VERIFIE(dit(echoue([&] { connexion("pi@hote.test", "root"); }, &code), "deux noms d'utilisateur") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hote.test", "pi", "", "", 0); }, &code), "le port 0 n'existe pas") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hote.test", "pi", "", "", 70000); }, &code), "le port 70000 n'existe pas") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hote.test", "pi", "", "", 22, "peut-être"); }, &code), "réglage inconnu pour la clé de l'hôte") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hote.test", "pi", "", "", 22, "accept-new", 0); }, &code), "délai de connexion") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hote.test", "pi", "deux\nlignes"); }, &code), "ni fin de ligne") && code == kBadValue);
    VERIFIE(dit(echoue([&] { connexion("hote.test", "pi", std::string("a\0b", 3)); }, &code), "ni fin de ligne") && code == kBadValue);

    // Ce qu'elle accepte, et ce qu'elle dit d'elle : jamais le mot de passe.
    VERIFIE(to_string(Ssh()) == "connexion SSH non créée");
    VERIFIE(to_string(connexion("  pi@hote.test ")) == "connexion SSH vers pi@hote.test");
    VERIFIE(to_string(connexion("hote.test")) == "connexion SSH vers hote.test");
    VERIFIE(to_string(connexion("[fe80::1%eth0]", " pi ", "secret", "", 2222)) == "connexion SSH vers pi@fe80::1%eth0, port 2222");
    VERIFIE(to_string(connexion("192.168.1.20", "pi", "framboise")) == "connexion SSH vers pi@192.168.1.20");
    VERIFIE(connexion("un_nom-bien.fait", "jean.dupont@exemple").target->user == "jean.dupont@exemple");   // un compte de domaine
    VERIFIE(connexion("pi@hote.test").target->user == "pi" && connexion("pi@hote.test").target->host == "hote.test");
    VERIFIE(connexion("a@b@hote.test").target->user == "a@b" && connexion("a@b@hote.test").target->host == "hote.test");

    // Les versions, telles que les clients les écrivent.
    const auto version_de = [](const char* text, int major, int minor) {
        ssh_detail::Client c;
        c.version = text;
        ssh_detail::parse_version(c);
        return c.major == major && c.minor == minor;
    };
    VERIFIE(version_de("OpenSSH_9.6p1 Ubuntu-3ubuntu13.5, OpenSSL 3.0.13 30 Jan 2024", 9, 6));
    VERIFIE(version_de("OpenSSH_for_Windows_8.6p1, LibreSSL 3.4.3", 8, 6));
    VERIFIE(version_de("OpenSSH_for_Windows_8.1p1, LibreSSL 3.0.2", 8, 1));
    VERIFIE(version_de("OpenSSH_10.0p2, OpenSSL 3.5.0", 10, 0));
    VERIFIE(version_de("OpenSSH_7.4", 7, 4));
    VERIFIE(version_de("Dropbear v2022.83", 0, 0) && version_de("", 0, 0) && version_de("OpenSSH_", 0, 0) && version_de("OpenSSH_9", 0, 0) && version_de("OpenSSH_9.", 0, 0));

    // Une commande, sa sortie, ses erreurs, son code.
    const Ssh pi = connexion("hote.test", "pi", "", cle);
    VERIFIE(lance(pi, "echo bonjour") == "bonjour" && g_errors.empty() && g_code == 0);
    VERIFIE(lance(pi, "  echo des  espaces  ") == "des espaces" && g_code == 0);
    VERIFIE(lance(pi, "printf 'a\\nb\\n\\n\\n'") == "a\nb" && g_code == 0);                 // les fins de ligne de la fin sont retirées
    VERIFIE(lance(pi, "printf '  dedans  '") == "  dedans  ");                               // et rien d'autre
    VERIFIE(lance(pi, "echo $FAUX_SSH_DISTANT; pwd") == "1\n" + std::string(std::getenv("FAUX_SSH_HOME")));
    VERIFIE(lance(pi, "echo oups >&2; exit 3").empty() && g_errors == "oups" && g_code == 3);
    VERIFIE(lance(pi, "echo dehors; echo dedans >&2") == "dehors" && g_errors == "dedans" && g_code == 0);
    VERIFIE(lance(pi, "true").empty() && g_errors.empty() && g_code == 0);
    VERIFIE(lance(pi, "echo \"l'été à «Noël»\"") == "l'été à «Noël»");
    // L'environnement d'ici ne passe pas : ni le secret, ni la marque.
    VERIFIE(lance(pi, "echo [$FILAIRE_SSH_SECRET$FILAIRE_SSH_ASKPASS]") == "[]");

    // Stricte : un code de sortie autre que 0 est une erreur, qui dit le code et la dernière ligne des erreurs.
    std::string message = echoue([&] { lance(pi, "echo avant; echo 'disque plein' >&2; exit 3", "", true); }, &code);
    VERIFIE(code == kLinkError && dit(message, "a fini sur pi@hote.test avec le code 3") && dit(message, "disque plein") && g_code == 3 && g_errors == "disque plein");
    VERIFIE(lance(pi, "echo tout va bien", "", true) == "tout va bien");

    // Son entrée.
    VERIFIE(lance(pi, "cat", "une ligne\nune autre\n") == "une ligne\nune autre");
    VERIFIE(lance(pi, "wc -c", std::string(100000, 'x')) == "100000");
    std::string gros;
    for (int k = 0; gros.size() < (std::size_t(3) << 20); ++k) gros += "ligne " + std::to_string(k) + " d'un gros envoi\n";
    gros += "fin";
    VERIFIE(lance(pi, "cat", gros) == gros);                                                  // elle part pendant que la sortie revient : rien ne se bloque
    VERIFIE(lance(pi, "echo fini", std::string(std::size_t(1) << 20, 'x')) == "fini");        // une commande qui ne lit pas son entrée
    VERIFIE(lance(pi, "head -c 5", gros) == "ligne");                                         // ou qui n'en lit que le début

    // Le délai : la commande est arrêtée, et c'est une erreur.
    auto t0 = std::chrono::steady_clock::now();
    message = echoue([&] { lance(pi, "sleep 20", "", false, 400); }, &code);
    VERIFIE(code == kLinkError && dit(message, "impossible d'exécuter « sleep 20 » sur pi@hote.test : pas fini dans le délai (400 ms), et arrêté"));
    VERIFIE(depuis(t0) < 5.0 && g_code == -1 && g_errors.empty());
    message = echoue([&] { lance(pi, "sleep 20", "", false, 2000); }, &code);
    VERIFIE(dit(message, "dans le délai (2 s)"));
    VERIFIE(lance(pi, "echo sans limite", "", false, -1) == "sans limite");

    // Ce qui échoue avant de partir.
    VERIFIE(dit(echoue([&] { lance(Ssh(), "ls"); }, &code), "connexion SSH jamais créée") && code == kLinkError);
    VERIFIE(dit(echoue([&] { lance(pi, " \t "); }, &code), "la commande à exécuter à distance est vide") && code == kBadValue);
    VERIFIE(dit(echoue([&] { lance(pi, "-oProxyCommand=calc"); }, &code), "ne commence pas par un tiret") && code == kBadValue);
    VERIFIE(dit(echoue([&] { lance(pi, std::string("ls\0-l", 5)); }, &code), "caractère nul") && code == kBadValue);
    VERIFIE(dit(echoue([&] { lance(pi, "ls", "", false, 0); }, &code), "délai de 0 ms") && code == kBadValue);
    VERIFIE(dit(echoue([&] { lance(pi, "ls", "", false, -2); }, &code), "délai de -2 ms") && code == kBadValue);
    VERIFIE(g_code == -1 && g_errors.empty());   // les sorties d'un bloc qui échoue ne gardent rien d'avant

    // La clé : introuvable (dit avant de partir), ou refusée par l'hôte.
    message = echoue([&] { lance(connexion("hote.test", "pi", "", dir + "/pas-de-cle"), "ls"); }, &code);
    VERIFIE(code == kFileError && dit(message, "clé SSH introuvable : « " + dir + "/pas-de-cle »"));
    message = echoue([&] { lance(connexion("hote.test", "pi", "", dir + "/autre-cle"), "ls"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "impossible d'exécuter « ls » sur pi@hote.test : hote.test n'accepte aucune des clés présentées") &&
            dit(message, "(pi@hote.test: Permission denied (publickey,password).)"));
    message = echoue([&] { lance(connexion("hote.test", "pi"), "ls"); }, &code);   // aucune clé donnée, et pas de mot de passe : ssh ne demande rien
    VERIFIE(code == kLinkError && dit(message, "n'accepte aucune des clés présentées"));
    message = echoue([&] { lance(connexion("hote.test", "root", "", cle), "ls"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "sur root@hote.test") && dit(message, "n'accepte aucune des clés"));

    // Les hôtes qui ne répondent pas comme il faut.
    message = echoue([&] { lance(connexion("inconnu.test", "pi", "", cle), "ls"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "hôte introuvable : « inconnu.test » n'est ni une adresse, ni un nom que le réseau connaît") &&
            dit(message, "(ssh: Could not resolve hostname inconnu.test: Name or service not known)"));
    message = echoue([&] { lance(connexion("refuse.test", "pi", "", cle, 2222), "ls"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "sur pi@refuse.test, port 2222 : connexion refusée par refuse.test:2222 : rien n'y écoute"));
    t0 = std::chrono::steady_clock::now();
    message = echoue([&] { lance(connexion("muet.test", "pi", "", cle, 22, "accept-new", 1000), "ls"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "pas de réponse de muet.test") && depuis(t0) > 0.9 && depuis(t0) < 8.0);
    message = echoue([&] { lance(connexion("change.test", "pi", "", cle), "ls"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "la clé de change.test n'est plus celle que cette machine connaît") && dit(message, "ssh-keygen -R change.test") &&
            dit(message, "(Host key verification failed.)"));
    // Sans vérification, ssh passe outre, et le dit sur sa sortie d'erreur.
    VERIFIE(lance(connexion("change.test", "pi", "", cle, 22, "no"), "echo passé") == "passé" && dit(g_errors, "REMOTE HOST IDENTIFICATION HAS CHANGED") && g_code == 0);

    // Une commande qui rend 255 : le code d'une connexion qui échoue. Sans rien sur sa sortie d'erreur, le message le dit.
    message = echoue([&] { lance(pi, "exit 255"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "la connexion a échoué sans que ssh dise pourquoi (ou bien la commande a rendu le code 255"));
    return 0;
}

// ------------------------------------------------------------------------------------------------
// La clé de l'hôte : accepter un inconnu, l'exiger connu, ne rien vérifier
// ------------------------------------------------------------------------------------------------
static int hotes(const std::string& dir)
{
    const std::string cle = dir + "/cle";
    const auto vers = [&](const char* host, const char* policy) { return ssh_connection(host, "pi", "", cle, 22, policy, 10000, ICI); };
    int32_t code = 0;
    // Exiger un hôte connu : le premier contact est refusé.
    std::string message = echoue([&] { lance(vers("neuf.test", "yes"), "echo oui"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "neuf.test n'est pas un hôte connu de cette machine") && dit(message, "(Host key verification failed.)"));
    // Par défaut : accepté, et retenu.
    VERIFIE(lance(vers("neuf.test", "accept-new"), "echo oui") == "oui" && g_errors.empty());
    VERIFIE(lance(vers("neuf.test", "yes"), "echo oui") == "oui");
    // Ne rien vérifier : accepté aussi.
    VERIFIE(lance(vers("autre.test", "no"), "echo oui") == "oui");
    return 0;
}

// ------------------------------------------------------------------------------------------------
// Le mot de passe : ssh le demande à ce programme, qui le lui rend
// ------------------------------------------------------------------------------------------------
static int motdepasse(const std::string& dir)
{
    const std::string cle = dir + "/cle";
    int32_t code = 0;
    const Ssh pi = ssh_connection("hote.test", "pi", "framboise", "", 22, "accept-new", 10000, ICI);
    VERIFIE(lance(pi, "echo entré") == "entré" && g_errors.empty() && g_code == 0);
    VERIFIE(lance(pi, "cat", "avec une entrée") == "avec une entrée");
    // Un mot de passe faux : un seul essai, et le message parle d'identifiants.
    std::string message = echoue([&] { lance(ssh_connection("hote.test", "pi", "fraise", "", 22, "accept-new", 10000, ICI), "echo entré"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "identifiants refusés par hote.test : le nom d'utilisateur, ou le mot de passe") && !dit(message, "fraise"));
    message = echoue([&] { lance(ssh_connection("hote.test", "root", "framboise", "", 22, "accept-new", 10000, ICI), "echo entré"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "identifiants refusés") && !dit(message, "framboise"));
    // Un mot de passe plein de signes : il arrive tel quel.
    setenv("FAUX_SSH_PASSWORD", "l'été \"$HOME\" \\ %d;", 1);
    VERIFIE(lance(ssh_connection("hote.test", "pi", "l'été \"$HOME\" \\ %d;", "", 22, "accept-new", 10000, ICI), "echo signes") == "signes");
    setenv("FAUX_SSH_PASSWORD", "framboise", 1);
    // Une clé protégée par une phrase secrète : le mot de passe est cette phrase.
    setenv("FAUX_SSH_PHRASE", "sésame ouvre-toi", 1);
    VERIFIE(lance(ssh_connection("hote.test", "pi", "sésame ouvre-toi", cle, 22, "accept-new", 10000, ICI), "echo par la clé") == "par la clé");
    // La même clé sans sa phrase : ssh ne demande rien, et l'hôte refuse.
    message = echoue([&] { lance(ssh_connection("hote.test", "pi", "", cle, 22, "accept-new", 10000, ICI), "echo non"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "n'accepte aucune des clés présentées"));
    // La phrase n'est pas la bonne, mais c'est le mot de passe du compte : ssh le redemande pour le compte, et entre.
    VERIFIE(lance(ssh_connection("hote.test", "pi", "framboise", cle, 22, "accept-new", 10000, ICI), "echo par le compte") == "par le compte");
    unsetenv("FAUX_SSH_PHRASE");
    // Une question par oui ou par non : ce programme n'y répond pas, et ssh renonce.
    message = echoue([&] { lance(ssh_connection("question.test", "pi", "framboise", "", 22, "accept-new", 10000, ICI), "echo non"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "question.test n'est pas un hôte connu"));
    // Un hôte qui a changé, sans vérification : ssh ne lui confie pas le mot de passe, et le message dit pourquoi.
    message = echoue([&] { lance(ssh_connection("change.test", "pi", "framboise", "", 22, "no", 10000, ICI), "echo non"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "la clé de change.test n'est plus celle que cette machine connaît") && dit(message, "(pi@change.test: Permission denied"));
    // Les fichiers aussi.
    ecrit(dir + "/secret.txt", "par mot de passe\n");
    ssh_upload(pi, dir + "/secret.txt", "secret-recu.txt", false, -1, ICI);
    VERIFIE(contenu(std::string(std::getenv("FAUX_SSH_HOME")) + "/secret-recu.txt") == "par mot de passe\n");
    // Et une liaison.
    const Link l = ssh_open(pi, "cat", false, ICI);
    std::string line;
    bool closed = false;
    VERIFIE(!link_write_line(l, "tenue", "lf", 5000, ICI) && !link_read_line(l, "lf", 5000, line, closed, ICI) && line == "tenue");
    link_close(l);
    return 0;
}

// ------------------------------------------------------------------------------------------------
// Un client trop ancien pour le mot de passe
// ------------------------------------------------------------------------------------------------
static int ancien(const std::string& dir)
{
    std::string version;
    VERIFIE(ssh_available(version) && version == "OpenSSH_8.2p1 Ubuntu-4ubuntu0.5, OpenSSL 1.1.1f  31 Mar 2020");
    int32_t code = 0;
    const std::string message = echoue([&] { lance(ssh_connection("hote.test", "pi", "framboise", "", 22, "accept-new", 10000, ICI), "echo non"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "un mot de passe demande OpenSSH 8.4 ou plus récent, et cette machine a « OpenSSH_8.2p1 Ubuntu-4ubuntu0.5") &&
            dit(message, "servez-vous d'une clé"));
    VERIFIE(dit(echoue([&] { ssh_open(ssh_connection("hote.test", "pi", "framboise", "", 22, "accept-new", 10000, ICI), "cat", false, ICI); }, &code), "demande OpenSSH 8.4"));
    // Avec une clé, il fait l'affaire.
    VERIFIE(lance(ssh_connection("hote.test", "pi", "", dir + "/cle", 22, "accept-new", 10000, ICI), "echo oui") == "oui");
    return 0;
}

// ------------------------------------------------------------------------------------------------
// Une machine sans client OpenSSH
// ------------------------------------------------------------------------------------------------
static int absent(const std::string& dir)
{
    std::string version = "(intact)";
    VERIFIE(!ssh_available(version) && version.empty());
    int32_t code = 0;
    const Ssh pi = ssh_connection("hote.test", "pi", "", dir + "/cle", 22, "accept-new", 10000, ICI);
    std::string message = echoue([&] { lance(pi, "ls"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "impossible d'exécuter « ls » sur pi@hote.test : « ssh » est introuvable sur cette machine ; installez le client OpenSSH"));
    message = echoue([&] { lance(ssh_connection("hote.test", "pi", "framboise", "", 22, "accept-new", 10000, ICI), "ls"); }, &code);
    VERIFIE(code == kLinkError && dit(message, "« ssh » est introuvable"));
    message = echoue([&] { ssh_open(pi, "", false, ICI); }, &code);
    VERIFIE(code == kLinkError && dit(message, "impossible d'ouvrir une liaison SSH vers pi@hote.test : « ssh » est introuvable"));
    message = echoue([&] { ssh_upload(pi, dir + "/cle", "x", false, -1, ICI); }, &code);
    VERIFIE(code == kLinkError && dit(message, "« scp » est introuvable sur cette machine"));
    message = echoue([&] { ssh_download(pi, "x", dir + "/x", false, -1, ICI); }, &code);
    VERIFIE(code == kLinkError && dit(message, "« scp » est introuvable sur cette machine"));
    return 0;
}

// ------------------------------------------------------------------------------------------------
// Une liaison vers une commande distante, ou vers l'interpréteur du compte
// ------------------------------------------------------------------------------------------------
static int liaison(const std::string& dir)
{
    const Ssh pi = ssh_connection("hote.test", "pi", "", dir + "/cle", 22, "accept-new", 10000, ICI);
    std::string line, name, kind, local, remote;
    bool closed = false;
    int32_t code = -5;

    const Link l = ssh_open(pi, "cat", false, ICI);
    link_info(l, name, kind, local, remote, ICI);
    VERIFIE(link_is_open(l) && name == "la session SSH vers pi@hote.test" && kind == "session SSH");
    VERIFIE(to_string(l) == "liaison ouverte (la session SSH vers pi@hote.test)");
    VERIFIE(!link_write_line(l, "bonjour", "lf", 5000, ICI) && !link_read_line(l, "lf", 5000, line, closed, ICI) && line == "bonjour" && !closed);
    VERIFIE(!link_query(l, "une question", "lf", 5000, line, closed, ICI) && line == "une question");
    VERIFIE(!link_finish(l, 5000, ICI) && !link_process_wait(l, 5000, code, ICI) && code == 0);
    link_close(l);
    VERIFIE(!link_is_open(l));

    // Sans commande : l'interpréteur du compte, qui lit ses ordres ligne après ligne.
    const Link s = ssh_open(pi, "", false, ICI);
    VERIFIE(!link_query(s, "echo salut $FAUX_SSH_DISTANT", "lf", 5000, line, closed, ICI) && line == "salut 1");
    VERIFIE(!link_query(s, "pwd", "lf", 5000, line, closed, ICI) && line == std::getenv("FAUX_SSH_HOME"));
    VERIFIE(!link_write_line(s, "exit 7", "lf", 5000, ICI) && !link_process_wait(s, 5000, code, ICI) && code == 7);
    link_close(s);

    // Sa sortie d'erreur jointe à sa sortie.
    const Link m = ssh_open(pi, "echo dehors; echo dedans >&2", true, ICI);
    VERIFIE(lignes(m) == "dehors|dedans|");
    VERIFIE(!link_process_wait(m, 5000, code, ICI) && code == 0);
    link_close(m);

    // Une connexion qui échoue : la liaison s'ouvre (ssh est lancé), puis se ferme sans rien, et le code est 255.
    const Link r = ssh_open(ssh_connection("refuse.test", "pi", "", dir + "/cle", 22, "accept-new", 10000, ICI), "cat", true, ICI);
    VERIFIE(lignes(r) == "ssh: connect to host refuse.test port 22: Connection refused|");
    VERIFIE(!link_process_wait(r, 5000, code, ICI) && code == 255);
    link_close(r);

    // Un programme qui ne finit pas de lui-même : « Arrêter le programme » l'arrête.
    const Link t = ssh_open(pi, "sleep 30", false, ICI);
    VERIFIE(link_process_wait(t, 200, code, ICI));
    link_process_stop(t, ICI);
    VERIFIE(!link_process_wait(t, 5000, code, ICI) && code != 0);
    link_close(t);

    int32_t e = 0;
    VERIFIE(dit(echoue([&] { ssh_open(Ssh(), "cat", false, ICI); }, &e), "connexion SSH jamais créée") && e == kLinkError);
    VERIFIE(dit(echoue([&] { ssh_open(pi, "-v", false, ICI); }, &e), "ne commence pas par un tiret") && e == kBadValue);
    return 0;
}

// ------------------------------------------------------------------------------------------------
// Les fichiers
// ------------------------------------------------------------------------------------------------
static int fichiers(const std::string& dir)
{
    namespace fs = std::filesystem;
    const std::string home = std::getenv("FAUX_SSH_HOME");
    const Ssh pi = ssh_connection("hote.test", "pi", "", dir + "/cle", 22, "accept-new", 10000, ICI);
    int32_t code = 0;
    ecrit(dir + "/envoi.txt", "mesures du banc\n12.4\n");
    fs::create_directories(home + "/depot");
    fs::create_directories(dir + "/arrivee");
    fs::create_directories(dir + "/campagne/essai 1");
    ecrit(dir + "/campagne/essai 1/a.csv", "1;2\n");
    ecrit(dir + "/campagne/notes.txt", "notes\n");

    // Envoyer : sous un autre nom, dans un dossier, par un chemin absolu.
    ssh_upload(pi, dir + "/envoi.txt", "recu.txt", false, -1, ICI);
    VERIFIE(contenu(home + "/recu.txt") == "mesures du banc\n12.4\n");
    ssh_upload(pi, "  " + dir + "/envoi.txt ", " depot/ ", false, 30000, ICI);
    VERIFIE(contenu(home + "/depot/envoi.txt") == "mesures du banc\n12.4\n");
    ssh_upload(pi, dir + "/envoi.txt", home + "/depot/absolu.txt", false, -1, ICI);
    VERIFIE(contenu(home + "/depot/absolu.txt") == "mesures du banc\n12.4\n");
    // Un dossier, avec son contenu.
    std::string message = echoue([&] { ssh_upload(pi, dir + "/campagne", "copie", false, -1, ICI); }, &code);
    VERIFIE(code == kFileError && dit(message, "est un dossier : cochez la propriété « Un dossier, avec son contenu »"));
    ssh_upload(pi, dir + "/campagne", "copie", true, -1, ICI);
    VERIFIE(contenu(home + "/copie/essai 1/a.csv") == "1;2\n" && contenu(home + "/copie/notes.txt") == "notes\n");

    // Récupérer : vers un fichier, dans un dossier (il garde son nom), un dossier entier.
    VERIFIE(ssh_download(pi, "recu.txt", dir + "/retour.txt", false, -1, ICI) == dir + "/retour.txt" && contenu(dir + "/retour.txt") == "mesures du banc\n12.4\n");
    VERIFIE(ssh_download(pi, "depot/absolu.txt", dir + "/arrivee", false, -1, ICI) == dir + "/arrivee/absolu.txt" &&
            contenu(dir + "/arrivee/absolu.txt") == "mesures du banc\n12.4\n");
    VERIFIE(ssh_download(pi, home + "/recu.txt", dir + "/arrivee/", false, -1, ICI) == dir + "/arrivee/recu.txt" && contenu(dir + "/arrivee/recu.txt") == "mesures du banc\n12.4\n");
    VERIFIE(ssh_download(pi, "copie", dir + "/arrivee", true, -1, ICI) == dir + "/arrivee/copie" && contenu(dir + "/arrivee/copie/essai 1/a.csv") == "1;2\n");

    // Ce qui manque, ici ou là-bas.
    message = echoue([&] { ssh_upload(pi, dir + "/pas-la.txt", "x", false, -1, ICI); }, &code);
    VERIFIE(code == kFileError && dit(message, "fichier à envoyer introuvable : « " + dir + "/pas-la.txt »"));
    message = echoue([&] { ssh_download(pi, "pas-la.txt", dir + "/x.txt", false, -1, ICI); }, &code);
    VERIFIE(code == kLinkError && dit(message, "impossible de prendre « pas-la.txt » sur pi@hote.test : fichier ou dossier introuvable") &&
            dit(message, "(scp: pas-la.txt: No such file or directory)"));
    message = echoue([&] { ssh_download(pi, "recu.txt", dir + "/pas-de-dossier/x.txt", false, -1, ICI); }, &code);
    VERIFIE(code == kFileError && dit(message, "le dossier où écrire « " + dir + "/pas-de-dossier/x.txt » n'existe pas"));
    message = echoue([&] { ssh_upload(pi, dir + "/envoi.txt", "pas-de-dossier/x.txt", false, -1, ICI); }, &code);
    VERIFIE(code == kLinkError && dit(message, "impossible d'envoyer « " + dir + "/envoi.txt » à pi@hote.test : fichier ou dossier introuvable"));
    VERIFIE(dit(echoue([&] { ssh_upload(pi, "", "x", false, -1, ICI); }, &code), "le chemin du fichier à envoyer est vide") && code == kBadValue);
    VERIFIE(dit(echoue([&] { ssh_upload(pi, dir + "/envoi.txt", " ", false, -1, ICI); }, &code), "le chemin d'arrivée, sur l'hôte, est vide") && code == kBadValue);
    VERIFIE(dit(echoue([&] { ssh_download(pi, "", dir + "/x", false, -1, ICI); }, &code), "le chemin du fichier à prendre, sur l'hôte, est vide") && code == kBadValue);
    VERIFIE(dit(echoue([&] { ssh_download(pi, "recu.txt", "", false, -1, ICI); }, &code), "le chemin où écrire le fichier est vide") && code == kBadValue);
    VERIFIE(dit(echoue([&] { ssh_upload(pi, dir + "/envoi.txt", "x", false, 0, ICI); }, &code), "délai de 0 ms") && code == kBadValue);
    VERIFIE(dit(echoue([&] { ssh_upload(Ssh(), dir + "/envoi.txt", "x", false, -1, ICI); }, &code), "connexion SSH jamais créée") && code == kLinkError);

    // Une connexion qui échoue : le message est celui de ssh, pas la dernière ligne de scp.
    message = echoue([&] { ssh_upload(ssh_connection("refuse.test", "pi", "", dir + "/cle", 22, "accept-new", 10000, ICI), dir + "/envoi.txt", "x", false, -1, ICI); }, &code);
    VERIFIE(code == kLinkError && dit(message, "connexion refusée par refuse.test") && dit(message, "(scp: Connection closed)"));
    message = echoue([&] { ssh_download(ssh_connection("hote.test", "pi", "", dir + "/autre-cle", 22, "accept-new", 10000, ICI), "recu.txt", dir + "/x.txt", false, -1, ICI); }, &code);
    VERIFIE(code == kLinkError && dit(message, "n'accepte aucune des clés présentées"));

    // Une adresse IPv6 : entre crochets devant le chemin (le journal du faux scp le montre).
    ssh_upload(ssh_connection("::1", "pi", "", dir + "/cle", 2222, "accept-new", 10000, ICI), dir + "/envoi.txt", "par-ipv6.txt", false, -1, ICI);
    VERIFIE(contenu(home + "/par-ipv6.txt") == "mesures du banc\n12.4\n");
    // Un chemin qui commence par un tiret reste un chemin.
    ecrit(dir + "/-r", "un nom piège\n");
    fs::current_path(dir);
    ssh_upload(pi, "-r", "piege.txt", false, -1, ICI);
    VERIFIE(contenu(home + "/piege.txt") == "un nom piège\n");
    // Un nom d'ici qui contient « : » n'est pas pris pour « hôte:chemin ».
    ecrit(dir + "/voie:1.csv", "1;2;3\n");
    ssh_upload(pi, "voie:1.csv", "voie-1.csv", false, -1, ICI);
    VERIFIE(contenu(home + "/voie-1.csv") == "1;2;3\n");
    VERIFIE(ssh_download(pi, "voie-1.csv", "retour:1.csv", false, -1, ICI) == "retour:1.csv" && contenu(dir + "/retour:1.csv") == "1;2;3\n");
    VERIFIE(ssh_detail::local_path("/tmp/a:b") == "/tmp/a:b" && ssh_detail::local_path("dossier/a:b") == "dossier/a:b" && ssh_detail::local_path("a.csv") == "a.csv");

    // Le délai : la copie est arrêtée.
    setenv("FAUX_SSH_LENT", "20", 1);
    const auto t0 = std::chrono::steady_clock::now();
    message = echoue([&] { ssh_upload(pi, dir + "/envoi.txt", "trop-tard.txt", false, 400, ICI); }, &code);
    VERIFIE(code == kLinkError && dit(message, "pas fini dans le délai (400 ms), et arrêté") && depuis(t0) < 5.0 && !fs::exists(home + "/trop-tard.txt"));
    unsetenv("FAUX_SSH_LENT");

    // Rien ne reste dans le dossier temporaire.
    int restes = 0;
    for (const auto& entry : fs::directory_iterator(fs::temp_directory_path()))
        if (entry.path().filename().string().rfind("filaire-ssh-", 0) == 0) ++restes;
    VERIFIE(restes == 0);
    return 0;
}

int main(int argc, char** argv)
{
    if (const int asked = ssh_askpass(argc, argv); asked >= 0) return asked;
    if (argc != 3) {
        std::printf("usage : banc_ssh <scène> <dossier>\n");
        return 2;
    }
    const std::string scene = argv[1], dir = argv[2];
    int r = 2;
    try {
        if (scene == "base") r = base(dir);
        else if (scene == "hotes") r = hotes(dir);
        else if (scene == "motdepasse") r = motdepasse(dir);
        else if (scene == "ancien") r = ancien(dir);
        else if (scene == "absent") r = absent(dir);
        else if (scene == "liaison") r = liaison(dir);
        else if (scene == "fichiers") r = fichiers(dir);
        else std::printf("scène inconnue : %s\n", scene.c_str());
    } catch (const Error& e) {
        std::printf("erreur inattendue (%d) : %s\n", e.code, e.message.c_str());
        return 1;
    }
    if (r != 0) return r;
    std::printf("ok (%d vérifications)\n", g_checks);
    return 0;
}
