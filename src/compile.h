// compile.h — la compilation d'un projet : ce qu'il faut refaire, et le refaire.
//
// Deux économies, l'une sur l'autre.
//   - Rien n'a changé depuis la dernière compilation réussie (0.34.1) : l'exécutable est déjà le bon, et
//     rien n'est lancé. Une marque, <projet>/build/compilation.json, garde l'empreinte de ce que cette
//     compilation a lu.
//   - Quelque chose a changé (0.35) : avec g++ ou clang++, chaque source se compile à part, vers son objet,
//     plusieurs à la fois ; un objet dont rien de ce qu'il lit n'a changé est repris tel quel, et seule
//     l'édition de liens est toujours refaite. Chaque objet a sa marque, <objet>.filaire. Avec MSVC, une
//     seule commande compile tout, en parallèle elle aussi (cl /MP).
#pragma once

#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "toolchain.h"
#include "workspace.h"

namespace fl {

// --- Rien n'a changé : ne rien lancer (0.34.1) ---
//
// L'empreinte de ce qu'une compilation consomme : le compilateur, sa version et sa cible, ses lignes de
// commande (options, sources, mode Débogage), et le contenu de chaque fichier du projet qu'elle lit (le code
// généré et le runtime de build/gen, les blocs C++ de blocs/). Deux empreintes égales : l'exécutable déjà
// produit est celui que la compilation referait. Les en-têtes et les bibliothèques que le projet prend hors de lui comptent
// s'il les nomme dans ses options (options.h). Ne sont pas vus : ceux que le compilateur trouve de lui-même (« Compiler »
// avec Maj, ou --rebuild, recompile alors).
std::string buildFingerprint(const PreparedBuild& build, const Toolchain& toolchain, const CompilePlan& plan);

// L'exécutable est-il à jour ? Il existe, et la dernière compilation réussie a laissé cette empreinte.
// output reçoit alors ce que le compilateur avait écrit : ses avertissements se rendent aux blocs comme
// si l'on venait de compiler.
bool buildUpToDate(const PreparedBuild& build, const std::string& fingerprint, std::string& output);

// Avant de compiler : la marque de la compilation précédente est retirée, pour qu'une compilation
// ratée ou interrompue ne laisse pas croire l'exécutable à jour. Après une compilation réussie : la
// marque est écrite, avec ce que le compilateur a dit. Dans les deux cas elle garde les anciens noms du
// programme, s'il en a changé : cleanProject les reconnaît (workspace.h).
void forgetBuild(const PreparedBuild& build);
void recordBuild(const PreparedBuild& build, const std::string& fingerprint, const Toolchain& toolchain, const std::string& output);

// --- Quelque chose a changé : ne refaire que cela, à plusieurs à la fois (0.35) ---

// Ce que la compilation fait savoir à qui l'affiche : la console de l'éditeur, le terminal. Les appels
// viennent d'un fil à la fois, dans l'ordre des sources quel que soit celui où ils finissent.
struct CompileSink {
    std::function<void(const std::string&)> command;   // une commande lancée, comme on la lirait dans un terminal
    std::function<void(const std::string&)> output;    // ce qu'un compilateur a écrit
    std::function<void(const std::string&)> note;      // « 2 fichiers à compiler sur 7 : les autres n'ont pas changé. »
};

struct CompileResult {
    bool started = true;   // faux : un compilateur n'a pas pu être lancé, et error dit pourquoi
    std::string error;
    int code = 0;          // 0 : tout est compilé, et lié
    std::string output;    // tout ce que les compilateurs ont écrit, y compris, pour un objet repris, ce qu'ils en avaient dit
    int compiled = 0;      // sources compilés cette fois
    int reused = 0;        // objets repris tels quels
};

class Compilation {
public:
    Compilation();
    ~Compilation();
    Compilation(const Compilation&) = delete;
    Compilation& operator=(const Compilation&) = delete;

    // Compile ce qui doit l'être, puis lie. force : tout refaire, sans reprendre aucun objet.
    CompileResult run(const Toolchain& toolchain, const PreparedBuild& build, const CompilePlan& plan, bool force, const CompileSink& sink);
    // Les commandes que les options du projet placent avant ou après la compilation (build.before, build.after), l'une après
    // l'autre. Chacune est une ligne pour l'interpréteur du poste (cmd sous Windows, sh ailleurs), lancée dans le dossier du
    // projet, avec le compilateur dans le PATH et build.variables dans l'environnement. Une ligne vide, ou qui commence par
    // « # », est passée. La première qui échoue arrête tout : code est le sien.
    CompileResult steps(const std::vector<std::string>& commands, const Toolchain& toolchain, const PreparedBuild& build, const CompileSink& sink);
    // Arrête ce qui est en cours, et ne lance plus rien. Depuis un autre fil que run() et steps().
    void cancel();

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

// Le nombre de compilateurs lancés à la fois : celui des cœurs de la machine, 16 au plus. La variable
// d'environnement FILAIRE_JOBS le fixe (1 : l'un après l'autre).
int compileJobs();

}  // namespace fl
