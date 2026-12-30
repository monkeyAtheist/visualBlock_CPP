// Les extraits de code que l'utilisateur garde pour les réutiliser, et ce que retiennent les champs d'un en-tête de fichier (sa
// société, son nom d'auteur). Ils sont à lui, pas à un projet ni à un workspace : un fichier « extraits.json », à côté de ses
// préférences (userConfigPath), qu'il peut emporter sur un autre poste.
//
//   { "format": "filaire-snippets", "snippets": [{ "name", "what", "code" }], "values": { "auteur": "…" } }
//
// Un fichier qui ne se lit pas n'est jamais récrit : JsonError dit pourquoi, et l'utilisateur garde ce qu'il contient.
#pragma once

#include <string>

#include "json.h"
#include "util.h"

namespace fl {

// { "snippets": […], "values": {…}, "file": chemin, "error": pourquoi il ne se lit pas (s'il y a lieu) }.
Json snippetStore();

// Garde un extrait. was : le nom de celui qu'il remplace ; vide, c'en est un nouveau.
void saveSnippet(const Json& snippet, const std::string& was);

void deleteSnippet(const std::string& name);

// Retient ces valeurs ; une valeur vide est oubliée.
void keepSnippetValues(const Json& values);

}  // namespace fl
