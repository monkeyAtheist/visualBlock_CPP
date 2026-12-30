// events.js — abonnements entre modules. Les modules d'interface s'abonnent aux événements émis
// par l'état et les documents ; ils ne se connaissent pas entre eux.
//
// state      : la liste des projets ou les réglages ont changé
// active     : le document actif a changé
// doc        : un document a été modifié (argument : le document)
// selection  : la sélection du document actif a changé
// analysis   : une vérification est revenue (argument : nom du projet)
// job        : l'état de la compilation / exécution a changé
// console    : nouvelle entrée de console { k, t } ; console-clear : effacement
// prefs      : une préférence de l'utilisateur a changé (theme.js) ; theme : le thème ou la police affichés ont changé
// panels     : un panneau a été replié ou déplié (panels.js)
// debug      : les points d'arrêt, les sondes ou l'état du programme débogué ont changé (debug.js)
// debug-place : montrer un bloc ou un fil d'un VI ouvert (argument : { doc, node, wire, select })
// before-run : un programme va partir (argument : { project, waits }) ; il attend les promesses que l'on ajoute à waits
// file-loaded   : le texte d'un fichier de code est arrivé, ou a été relu (argument : la page)
// file-symbols  : ce que définit un fichier de code a changé (argument : la page)
// file-caret    : le curseur d'un fichier de code a bougé (argument : { page, line, column, chosen, symbol })
// project-search : on cherche dans les fichiers d'un projet (argument : { project, text, word })
// library-entry : une fiche de l'explorateur de bibliothèques s'ouvre (argument : la fiche)
// snippets      : les extraits de code de l'utilisateur ont été lus, ou ont changé

const handlers = {};

export function on(name, fn) {
  (handlers[name] ||= []).push(fn);
}

export function emit(name, arg) {
  for (const fn of handlers[name] || []) fn(arg);
}
