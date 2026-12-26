// fl_dialog.h — les boîtes de dialogue des programmes générés par Filaire (0.61) : un message, une question, une saisie.
// En-tête seul, C++17, sur fl_runtime.h ; copié tel quel dans build/gen.
//
// Dans un programme à IHM, la boîte s'ouvre dans sa fenêtre et le diagramme attend la réponse (panel_transport.h) ; pour
// un VI exécuté depuis sa face-avant, dans l'éditeur, elle s'ouvre sur sa face-avant. Dans tout autre programme, elle
// passe par la console : le message s'y écrit, la question et la saisie s'y posent.
#pragma once

#include <string>

#include "fl_runtime.h"
#include "panel_transport.h"

namespace flrt {

// Une boîte sur une ligne de console : « Titre : texte », ou le texte seul.
inline std::string dialog_line(const std::string& title, const std::string& text)
{
    return title.empty() ? text : title + " : " + text;
}

// « Message » : montre le message, et attend qu'on l'ait lu (le bouton « OK »). Sans IHM : l'écrit dans la console, et
// continue.
inline void dialog_message(const std::string& text, const std::string& title)
{
    fl::panel::Dialog d;
    d.kind = "message";
    d.title = title;
    d.text = text;
    d.buttons = {"OK"};
    fl::panel::Answer a;
    if (fl::panel::ask(d, a)) return;
    write_line(dialog_line(title, text));
}

// « Question » : deux boutons, vrai pour le premier. Sans IHM : posée dans la console, où l'on répond par o ou n.
inline bool dialog_question(const std::string& text, const std::string& title, const std::string& yes, const std::string& no, const char* where)
{
    fl::panel::Dialog d;
    d.kind = "question";
    d.title = title;
    d.text = text;
    d.buttons = {yes.empty() ? std::string("Oui") : yes, no.empty() ? std::string("Non") : no};
    fl::panel::Answer a;
    if (fl::panel::ask(d, a)) return a.button == 0;
    return ask_bool(dialog_line(title, text) + " (o/n) ", where);
}

// « Saisir une valeur » : un champ de texte, « Valider » et « Annuler ». validated : faux si la boîte a été refermée sans
// valider ; le texte rendu est alors celui de départ. Sans IHM : demandé dans la console ; une ligne vide garde le texte
// de départ, et la fin de la saisie vaut « Annuler ».
inline std::string dialog_input(const std::string& text, const std::string& title, const std::string& initial, bool& validated)
{
    fl::panel::Dialog d;
    d.kind = "input";
    d.title = title;
    d.text = text;
    d.value = initial;
    d.buttons = {"Valider", "Annuler"};
    d.cancel = true;
    fl::panel::Answer a;
    if (fl::panel::ask(d, a)) {
        validated = a.button == 0;
        return validated ? a.text : initial;
    }
    const Guard guard(Lock::Input);   // l'invite et sa réponse vont ensemble
    write_text(dialog_line(title, text) + (initial.empty() ? std::string(" ") : " [" + initial + "] "));
    std::string line;
    validated = next_line(line);
    if (!validated) {
        write_line("");   // l'invite reste sans réponse : sa ligne se termine quand même
        return initial;
    }
    return line.empty() ? initial : line;
}

}  // namespace flrt
