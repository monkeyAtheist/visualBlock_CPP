// library.h — la sortie d'un projet en bibliothèque : une DLL, ou une bibliothèque statique, que des programmes écrits
// hors de Filaire appellent. (Appeler la DLL d'un autre depuis un diagramme, c'est dll.h.)
//
// project.json dit ce que le projet produit (« type » : « exe », « dll » ou « lib ») et les VI qu'il exporte (« exports »,
// leurs noms). Chaque VI exporté devient une fonction C, <Projet>_<VI>, déclarée dans <Projet>.h, que le build pose à côté
// de la bibliothèque : un même en-tête pour le C et le C++, pour la DLL et pour la bibliothèque statique.
//
// L'interface est du C pur, la seule que tous les compilateurs et tous les langages partagent :
//   - un nombre passe par valeur, ou par pointeur s'il sort ; un booléen et une énumération sont des int32_t ;
//   - une chaîne est un char* en UTF-8 ; un tableau à une dimension, un pointeur et un nombre d'éléments ;
//   - une chaîne ou un tableau rendu est alloué par la bibliothèque, et libéré par <Projet>_free ;
//   - la fonction rend 0, ou un code d'erreur : aucune exception ne sort de la bibliothèque.
// Un VI dont une entrée ou une sortie n'a pas d'équivalent (un cluster, une image, un objet…) ne s'exporte pas.
#pragma once

#include <string>
#include <vector>

#include "analysis.h"
#include "model.h"

namespace fl {

struct GeneratedFile;

// Le début du nom des fonctions d'un projet : celui de sa bibliothèque, qu'un nom qui commence par un chiffre fait précéder
// de « bib ».
std::string exportPrefix(const Project& project);
// La fonction C d'un VI : « Mesures_Moyenne ».
std::string exportName(const Project& project, const ProjectAnalysis& analysis, const std::string& vi);
// Pourquoi ce VI ne s'exporte pas ; vide s'il le peut. Ne dit rien des erreurs de son diagramme.
std::string exportRefusal(const Project& project, const ProjectAnalysis& analysis, const std::string& vi);

// Le nom, dans build/gen, de l'en-tête de la bibliothèque et du source de ses fonctions : bib_<Projet>.h et .cpp.
std::string libraryFile(const Project& project);
// L'en-tête. windowsLibs, otherLibs : ce que demande l'édition de liens d'un programme qui prend la bibliothèque statique.
GeneratedFile libraryHeader(const Project& project, const ProjectAnalysis& analysis, const std::string& windowsLibs, const std::string& otherLibs);
// Le source : chaque fonction convertit ses entrées, appelle le VI et rend ses sorties. defines : les définitions que
// fl_runtime.h attend, celles des autres fichiers du projet.
GeneratedFile librarySource(const Project& project, const ProjectAnalysis& analysis, const std::string& defines);

}  // namespace fl
