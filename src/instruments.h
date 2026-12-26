// Bibliothèque d'instruments (0.30) : des profils, chacun la liste des commandes d'un instrument
// (ou d'une famille, le SCPI générique), avec leurs paramètres et le transport conseillé.
//
// Les profils intégrés viennent de resources/instruments/ et ne se modifient pas ; ceux de
// l'utilisateur sont rangés dans <workspace>/.instruments.json, un tableau de profils. Le format est
// décrit dans docs/instruments-profils.md et resources/instruments/instrument-profile.schema.json.
//
// Une erreur de format lève JsonError, dont le message dit quel champ ne va pas : le serveur la
// rend telle quelle à l'éditeur.
#pragma once

#include <string>

#include "json.h"
#include "util.h"

namespace fl {

// { "builtin": [profils intégrés], "custom": [profils de l'utilisateur], "workspace": chemin }.
Json instrumentCatalog(const fs::path& workspace);

// Vérifie un profil, ou lève JsonError.
void validateInstrumentProfile(const Json& profile);

// Ajoute un profil de l'utilisateur (replace faux), ou remplace celui de même identifiant (replace).
void saveInstrumentProfile(const fs::path& workspace, const Json& profile, bool replace);

// Retire un profil de l'utilisateur.
void deleteInstrumentProfile(const fs::path& workspace, const std::string& id);

}  // namespace fl
