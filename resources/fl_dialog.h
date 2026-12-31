// fl_dialog.h — les boîtes de dialogue des programmes générés par Filaire (0.61) : un message, une question, une saisie ; les
// popups et les notifications (après la 0.62). En-tête seul, C++17, sur fl_runtime.h ; copié tel quel dans build/gen.
//
// Dans un programme à IHM, la boîte s'ouvre dans sa fenêtre et le diagramme attend la réponse (panel_transport.h) ; pour
// un VI exécuté depuis sa face-avant, dans l'éditeur, elle s'ouvre sur sa face-avant. Dans tout autre programme, elle
// passe par la console : le message s'y écrit, la question et la saisie s'y posent.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <string>
#include <utility>
#include <vector>

#include "fl_runtime.h"
#include "panel_transport.h"

namespace flrt {

// Une boîte sur une ligne de console : « Titre : texte » ; l'un ou l'autre quand il est seul.
inline std::string dialog_line(const std::string& title, const std::string& text)
{
    return title.empty() ? text : text.empty() ? title : title + " : " + text;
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

// ----------------------------------------------------------------------------------------
// Les popups et les notifications (après la 0.62)
// ----------------------------------------------------------------------------------------

// La nature d'une popup, telle que la fenêtre l'attend : une popup neutre n'en dit rien.
inline std::string popup_nature(const std::string& word) { return word == "neutral" ? std::string() : word; }

// Ce qu'elle met devant sa ligne de console : « [Avertissement] » ; rien pour une popup neutre.
inline std::string popup_word(const std::string& nature)
{
    static const char* const words[][2] = {{"info", "Information"}, {"success", "Réussite"}, {"warning", "Avertissement"}, {"error", "Erreur"}, {"question", "Question"}};
    for (const auto& word : words)
        if (nature == word[0]) return "[" + std::string(word[1]) + "] ";
    return std::string();
}

// Une popup : réglée ligne à ligne, puis ouverte par « open », qui attend la réponse.
//
//   flrt::PopupBox("Avant de démarrer", "Cochez chaque point.")
//       .nature("warning")
//       .buttons({"Démarrer", "Annuler"})
//       .boxes(points)
//       .all_checked()
//       .open(ok, button, checked, all);
//
// « button » vaut 1 pour le premier bouton (A), 0 pour le deuxième (B), 2 pour le troisième (C) ; −1 quand la popup s'est
// refermée sans réponse : sa croix, la touche Échap, son délai, la fenêtre du programme. « ok » n'est vrai que pour A. A et C
// rendent ce que l'utilisateur a laissé ; B, ou l'absence de réponse, ce qu'il y avait au départ.
//
// Sans IHM, elle passe par la console : ses boutons, ses cases et ses réponses s'y choisissent par leur numéro. Un délai n'y
// compte pas, et une popup qui n'a rien à demander s'y écrit sans attendre.
class PopupBox {
public:
    PopupBox(const std::string& title, const std::string& text)
    {
        d_.kind = "popup";
        d_.title = title;
        d_.text = text;
        d_.buttons = {"OK"};
    }

    // « info », « success », « warning », « error » ou « question » : son logo et sa couleur ; « neutral » : ni l'un ni l'autre.
    PopupBox& nature(const std::string& word)
    {
        d_.nature = popup_nature(word);
        return *this;
    }
    // Les textes de ses boutons, trois au plus : A, B, C. Aucun : elle se ferme par sa croix, ou d'elle-même.
    PopupBox& buttons(std::vector<std::string> labels)
    {
        static const char* const usual[] = {"OK", "Annuler", "Autre"};
        if (labels.size() > 3) labels.resize(3);
        for (std::size_t k = 0; k < labels.size(); ++k)
            if (labels[k].empty()) labels[k] = usual[k];
        d_.buttons = std::move(labels);
        return *this;
    }
    // Elle peut se refermer sans réponse, par sa croix ou la touche Échap.
    PopupBox& closable()
    {
        d_.cancel = true;
        return *this;
    }
    // Elle se referme d'elle-même au bout de ce temps : comme par A (« a »), comme par B (« b »), ou sans réponse.
    PopupBox& closes_after(double seconds, const std::string& as = std::string())
    {
        d_.delay = seconds > 0 ? static_cast<long long>((std::min)(seconds, 1e9) * 1000) : 0;
        d_.late = as == "a" ? 0 : as == "b" ? 1 : -1;
        return *this;
    }
    PopupBox& width(int pixels)
    {
        d_.width = pixels;
        return *this;
    }
    // Une image, sous son texte (flrt::Image ; ce fichier n'a pas besoin de fl_image.h).
    template <typename Image>
    PopupBox& picture(const Image& image)
    {
        d_.picture.width = image.width();
        d_.picture.height = image.height();
        d_.picture.pixels = image.pixels();
        return *this;
    }

    // Des cases à cocher ; puis celles qui le sont au départ, dans l'ordre.
    PopupBox& boxes(const std::vector<std::string>& items)
    {
        d_.kind = "check";
        d_.items = items;
        return *this;
    }
    PopupBox& checked(const std::vector<bool>& on)
    {
        d_.on = on;
        return *this;
    }
    // Une réponse parmi plusieurs, toutes sous les yeux ; puis celle qui est choisie au départ, son rang compté de 0.
    PopupBox& choices(const std::vector<std::string>& items)
    {
        d_.kind = "choose";
        d_.items = items;
        d_.look = "list";
        return *this;
    }
    PopupBox& chosen(int32_t rank)
    {
        d_.pick = static_cast<int>(rank);
        return *this;
    }
    // Les mêmes, dans une liste qui se déplie ; ou un bouton chacune, à la place de A.
    PopupBox& as_menu()
    {
        d_.look = "menu";
        return *this;
    }
    PopupBox& as_buttons()
    {
        d_.look = "buttons";
        return *this;
    }
    // Un texte à saisir, sur une ligne ; ou qu'on ne lit pas à l'écran, un mot de passe ; ou sur plusieurs lignes.
    PopupBox& entry(const std::string& initial)
    {
        d_.kind = "prompt";
        d_.value = initial;
        d_.look = "line";
        return *this;
    }
    PopupBox& secret()
    {
        d_.look = "secret";
        return *this;
    }
    PopupBox& lines()
    {
        d_.look = "lines";
        return *this;
    }
    // Un nombre à saisir.
    PopupBox& number(double initial)
    {
        d_.kind = "number";
        d_.check = "f64";
        d_.look = "field";
        start_ = initial;
        return *this;
    }

    // Ce qu'il faut pour que A s'active : toutes les cases cochées, au moins une ; une réponse choisie, quelque chose d'écrit.
    PopupBox& all_checked()
    {
        d_.need = 2;
        return *this;
    }
    PopupBox& one_checked()
    {
        d_.need = 1;
        return *this;
    }
    PopupBox& required()
    {
        d_.need = 1;
        return *this;
    }
    // D'un texte : ce que montre la saisie vide ; le plus de caractères, 0 sans limite.
    PopupBox& example(const std::string& hint)
    {
        d_.hint = hint;
        return *this;
    }
    PopupBox& longest(int32_t letters)
    {
        d_.most = letters > 0 ? static_cast<int>(letters) : 0;
        return *this;
    }
    // D'un nombre : un entier ; son unité, montrée à côté.
    PopupBox& whole()
    {
        d_.check = "i32";
        return *this;
    }
    PopupBox& unit(const std::string& name)
    {
        d_.hint = name;
        return *this;
    }
    // Ses bornes, comprises : l'une, l'autre, ou les deux.
    PopupBox& at_least(double low)
    {
        d_.low = low;
        return *this;
    }
    PopupBox& at_most(double high)
    {
        d_.high = high;
        return *this;
    }
    // Un curseur, d'une borne à l'autre ; sans deux bornes, un champ quand même. step : son pas ; 0, une centaine de crans.
    PopupBox& slider(double step = 0)
    {
        d_.look = "slider";
        d_.step = step > 0 && std::isfinite(step) ? step : 0;
        return *this;
    }

    // L'ouvre, et attend la réponse.
    void open(bool& ok, int32_t& button) { settle(ok, button); }
    void open(bool& ok, int32_t& button, std::vector<bool>& checked, bool& all)
    {
        checked = settle(ok, button) ? answer_.on : d_.on;
        checked.resize(d_.items.size(), false);   // la réponse vient d'une page
        all = std::find(checked.begin(), checked.end(), false) == checked.end();
    }
    void open(bool& ok, int32_t& button, int32_t& rank, std::string& choice)
    {
        rank = settle(ok, button) ? answer_.pick : d_.pick;
        choice = rank >= 0 ? d_.items[static_cast<std::size_t>(rank)] : std::string();
    }
    void open(bool& ok, int32_t& button, std::string& text) { text = settle(ok, button) ? answer_.text : d_.value; }
    void open(bool& ok, int32_t& button, double& value)
    {
        const double none = std::numeric_limits<double>::infinity();
        if (std::isnan(d_.low)) d_.low = -none;
        if (std::isnan(d_.high)) d_.high = none;
        if (d_.low > d_.high) std::swap(d_.low, d_.high);
        if (d_.check == "i32") {
            start_ = std::round(start_) + 0.0;   // −0,4 donne 0, et non « -0 »
            // Entre 0,5 et 9,5, les entiers vont de 1 à 9 ; s'il n'y en a aucun, les bornes restent telles qu'on les a données.
            const double first = std::ceil(d_.low), last = std::floor(d_.high);
            if (first <= last) {
                d_.low = first;
                d_.high = last;
            }
        }
        double shown = start_;
        if (d_.look == "slider" && !(d_.high > d_.low && std::isfinite(d_.low) && std::isfinite(d_.high))) d_.look = "field";
        if (d_.look == "slider") shown = std::isfinite(start_) ? (std::min)((std::max)(start_, d_.low), d_.high) : d_.low;
        d_.value = std::isfinite(shown) ? to_string(shown) : std::string();
        value = start_;
        double typed = 0;
        if (settle(ok, button) && read_number(answer_.text, typed)) value = (std::min)((std::max)(typed, d_.low), d_.high);
    }

private:
    // Vrai si ce que l'utilisateur a laissé compte : un autre bouton que B l'a refermée.
    bool settle(bool& ok, int32_t& button)
    {
        if (d_.buttons.empty() && d_.delay == 0) d_.cancel = true;   // rien d'autre ne la fermerait
        d_.on.resize(d_.items.size(), false);
        if (d_.pick < 0 || static_cast<std::size_t>(d_.pick) >= d_.items.size()) d_.pick = -1;
        if ((d_.kind == "check" || d_.kind == "choose") && d_.items.empty()) d_.need = 0;   // rien à cocher ni à choisir : rien à attendre
        if (d_.kind == "choose" && d_.items.empty()) d_.look = "list";
        if (!fl::panel::ask(d_, answer_)) in_console();
        const int chosen = answer_.button >= 0 && answer_.button < 3 ? answer_.button : -1;   // la réponse vient d'une page
        ok = chosen == 0;
        button = chosen == 0 ? 1 : chosen == 1 ? 0 : chosen;
        return chosen == 0 || chosen > 1;
    }

    // Le nombre écrit là, tel que la popup l'attend ; ses bornes ne sont pas regardées.
    bool read_number(const std::string& typed, double& x) const
    {
        if (d_.check != "i32") return typed_number(typed, x) && std::isfinite(x);
        int32_t whole = 0;
        if (!parse_i32(typed, whole)) return false;
        x = whole;
        return true;
    }

    // --- La console ---

    // Une demande et sa réponse. Faux quand il n'y a plus rien à lire : la popup reste sans réponse.
    static bool typed_line(const std::string& prompt, std::string& line)
    {
        write_text(prompt);
        if (next_line(line)) return true;
        write_line("");
        return false;
    }
    // Les nombres d'une ligne, « 1 3, 4 ». Faux si elle dit autre chose.
    static bool typed_ranks(const std::string& line, std::vector<std::size_t>& ranks)
    {
        ranks.clear();
        std::size_t at = 0;
        while (at < line.size()) {
            const char c = line[at];
            if (c == ' ' || c == '\t' || c == ',' || c == ';') {
                ++at;
                continue;
            }
            std::size_t rank = 0;
            const std::size_t from = at;
            for (; at < line.size() && line[at] >= '0' && line[at] <= '9' && at - from < 6; ++at) rank = rank * 10 + static_cast<std::size_t>(line[at] - '0');
            if (at == from) return false;
            ranks.push_back(rank);
        }
        return true;
    }
    static std::string comma(double x)   // comme on l'écrit dans une phrase : « 0,5 »
    {
        std::string text = to_string(x);
        for (char& c : text)
            if (c == '.') c = ',';
        return text;
    }

    void in_console()
    {
        const Guard guard(Lock::Input);   // ce qui s'écrit et ce qu'on y répond vont ensemble
        answer_ = fl::panel::Answer();
        const std::string said = popup_word(d_.nature) + dialog_line(d_.title, d_.text);
        if ((d_.kind == "check" || d_.kind == "choose") && d_.items.empty()) console_buttons(said);   // rien à cocher ni à choisir
        else if (d_.kind == "check") console_boxes(said);
        else if (d_.kind == "choose") console_choices(said);
        else if (d_.kind == "prompt" || d_.kind == "number") console_entry(said);
        else console_buttons(said);
    }

    void console_buttons(const std::string& said)
    {
        write_line(said);
        if (d_.buttons.size() < 2) {
            answer_.button = d_.buttons.empty() ? -1 : 0;   // rien à choisir : le programme continue
            return;
        }
        std::string prompt = d_.buttons[0] + " (1)" + (d_.buttons.size() > 2 ? ", " : " ou ") + d_.buttons[1] + " (0)";
        if (d_.buttons.size() > 2) prompt += " ou " + d_.buttons[2] + " (2)";
        for (std::string line; typed_line(prompt + " ? ", line);) {
            std::vector<std::size_t> ranks;
            const bool number = typed_ranks(line, ranks);
            if (number && ranks.empty()) answer_.button = 0;   // Entrée seule : le premier bouton, comme dans une fenêtre
            else if (number && ranks.size() == 1 && ranks[0] < d_.buttons.size()) answer_.button = ranks[0] == 1 ? 0 : ranks[0] == 0 ? 1 : 2;
            if (answer_.button >= 0) return;
            write_line("Répondez par le numéro d'un bouton.");
        }
    }

    // La fin d'une invite : comment choisir B, s'il y en a un.
    std::string or_b() const { return d_.buttons.size() > 1 ? " ; 0 : " + d_.buttons[1] : std::string(); }

    void console_boxes(const std::string& said)
    {
        if (!said.empty()) write_line(said);
        std::vector<bool> on = d_.on;
        for (std::size_t k = 0; k < d_.items.size(); ++k) write_line("  " + std::to_string(k + 1) + (on[k] ? ". [x] " : ". [ ] ") + d_.items[k]);
        for (std::string line; typed_line("Les numéros à cocher (« tout » : toutes" + or_b() + ") : ", line);) {
            std::vector<std::size_t> ranks;
            if (line == "tout" || line == "toutes" || line == "« tout »") {
                on.assign(d_.items.size(), true);
            } else if (!typed_ranks(line, ranks) || std::any_of(ranks.begin(), ranks.end(), [&](std::size_t rank) { return rank > d_.items.size(); })) {
                write_line("Des numéros de la liste sont attendus, séparés par des espaces.");
                continue;
            } else if (!ranks.empty()) {   // une ligne vide garde ce qui est coché au départ
                on.assign(d_.items.size(), false);
                for (const std::size_t rank : ranks)
                    if (rank > 0) on[rank - 1] = true;
                if (d_.buttons.size() > 1 && ranks == std::vector<std::size_t>{0}) {
                    answer_.button = 1;
                    return;
                }
            }
            const auto count = std::count(on.begin(), on.end(), true);
            if (d_.need == 2 && static_cast<std::size_t>(count) < on.size()) write_line("Cochez toutes les cases pour continuer.");
            else if (d_.need == 1 && count == 0) write_line("Cochez au moins une case pour continuer.");
            else {
                answer_.button = 0;
                answer_.on = on;
                return;
            }
        }
    }

    void console_choices(const std::string& said)
    {
        if (!said.empty()) write_line(said);
        for (std::size_t k = 0; k < d_.items.size(); ++k) write_line("  " + std::to_string(k + 1) + ". " + d_.items[k]);
        const std::string usual = d_.pick < 0 ? std::string() : " [" + std::to_string(d_.pick + 1) + "]";
        for (std::string line; typed_line("Le numéro de votre réponse (1 à " + std::to_string(d_.items.size()) + or_b() + ")" + usual + " : ", line);) {
            std::vector<std::size_t> ranks;
            const bool number = typed_ranks(line, ranks);
            if (number && ranks.empty() && (d_.pick >= 0 || d_.need == 0)) {
                answer_.button = 0;
                answer_.pick = d_.pick;
                return;
            }
            if (number && ranks.size() == 1 && ranks[0] == 0 && d_.buttons.size() > 1) {
                answer_.button = 1;
                return;
            }
            if (number && ranks.size() == 1 && ranks[0] > 0 && ranks[0] <= d_.items.size()) {
                answer_.button = 0;
                answer_.pick = static_cast<int>(ranks[0] - 1);
                return;
            }
            write_line("Le numéro d'une réponse est attendu.");
        }
    }

    // Une ligne vide garde la valeur de départ ; la fin de la saisie vaut une popup refermée sans réponse.
    void console_entry(const std::string& said)
    {
        const bool number = d_.kind == "number";
        const std::string unit = number && !d_.hint.empty() ? " (" + d_.hint + ")" : std::string();
        const std::string usual = d_.value.empty() || d_.look == "secret" ? std::string(" ") : " [" + d_.value + "] ";
        for (std::string line; typed_line(said + unit + usual, line);) {
            if (line.empty()) line = d_.value;
            double x = 0;
            if (number && !read_number(line, x)) {
                write_line(d_.check == "i32" ? "Un nombre entier est attendu, par exemple 12, -3 ou 0x1F." : "Un nombre est attendu, par exemple 12 ou 3,5.");
            } else if (number && (x < d_.low || x > d_.high)) {
                write_line("Un nombre " + (!std::isfinite(d_.high) ? "d'au moins " + comma(d_.low) : !std::isfinite(d_.low) ? "d'au plus " + comma(d_.high) : "de " + comma(d_.low) + " à " + comma(d_.high)) +
                           " est attendu.");
            } else if (!number && d_.need == 1 && line.empty()) {
                write_line("Écrivez quelque chose pour continuer.");
            } else if (!number && d_.most > 0 && letters(line) > static_cast<std::size_t>(d_.most)) {
                write_line(std::to_string(d_.most) + (d_.most > 1 ? " caractères au plus." : " caractère au plus."));
            } else {
                answer_.button = 0;
                answer_.text = line;
                return;
            }
        }
    }
    // Les caractères d'un texte UTF-8 : les octets de suite ne comptent pas.
    static std::size_t letters(const std::string& text)
    {
        return static_cast<std::size_t>(std::count_if(text.begin(), text.end(), [](char c) { return (static_cast<unsigned char>(c) & 0xC0u) != 0x80u; }));
    }

    fl::panel::Dialog d_;
    fl::panel::Answer answer_;
    double start_ = 0;   // « number » : la valeur de départ
};

// « Notification » : une information dans un coin de la fenêtre — « tr », en haut à droite ; « tl », « br », « bl » —, sans que le
// diagramme attende. seconds : ce qu'elle dure ; 0 : jusqu'à ce qu'on la ferme. Sans IHM : écrite dans la console.
inline void notification(const std::string& title, const std::string& text, const std::string& nature = std::string(), double seconds = 5, const std::string& corner = "tr")
{
    fl::panel::Notice notice;
    notice.nature = popup_nature(nature);
    notice.title = title;
    notice.text = text;
    notice.corner = corner;
    notice.lasts = seconds > 0 ? static_cast<long long>((std::min)(seconds, 1e9) * 1000) : 0;
    if (!fl::panel::notify(notice)) write_line(popup_word(nature) + dialog_line(title, text));
}

}  // namespace flrt
