/* ui_api.h : ce que le code d'un projet textuel fait de son IHM. Filaire recopie ce qui suit, tel quel, dans le ui.h de
   chaque projet, sous les noms de ses éléments ; ui_transport.cpp le réalise. Du C, de C89 à C23, et du C++ depuis C++11 :
   ni « // », ni « long long », ni virgule après le dernier nom d'une énumération. */
#ifndef FILAIRE_UI_API
#define FILAIRE_UI_API

#ifdef __cplusplus
#include <string>
#include <type_traits>
#include <vector>
extern "C" {
#endif

/* --- Ce qui arrive ---------------------------------------------------------------------------------------------- */

/* Ce que l'utilisateur vient de faire : le champ « kind » d'un événement. */
enum {
    UI_EVENT_CHANGE = 1,        /* il a réglé l'élément : sa valeur, son choix, son onglet, son article de menu */
    UI_EVENT_CLOSE = 2,         /* il a fermé la fenêtre */
    UI_EVENT_CLICK = 3,         /* un clic : « x » et « y » disent où */
    UI_EVENT_DOUBLE_CLICK = 4,
    UI_EVENT_KEY = 5,           /* une touche, dans « key » */
    UI_EVENT_FOCUS = 6,         /* le clavier vient à l'élément */
    UI_EVENT_BLUR = 7,          /* il le quitte */
    UI_EVENT_CELL = 8,          /* une case d'un tableur a changé : « row », « col » */
    UI_EVENT_PICK = 9,          /* une case d'un tableur est choisie */
    UI_EVENT_OPEN = 10,         /* une branche d'un arbre est ouverte, dans « item » et « name » */
    UI_EVENT_FOLD = 11,         /* elle est refermée */
    UI_EVENT_TIMER = 12         /* une minuterie (ui_every) : son numéro est dans « item » */
};

/* Ce que reçoit une de vos fonctions. Rien n'y est à libérer ; un texte n'est jamais NULL, et vit le temps de l'appel. */
typedef struct UiEvent {
    int element;                /* UI_... : l'élément ; UI_WINDOW : la fenêtre */
    int kind;                   /* UI_EVENT_... : ce qui est arrivé */
    double value;               /* sa valeur : un nombre ; 1 ou 0 pour un bouton ; le rang d'un choix, d'un onglet */
    double old_value;           /* celle d'avant (UI_EVENT_CHANGE) */
    const char *text;           /* la même valeur, en texte */
    const char *old_text;
    int item;                   /* le rang d'un choix, d'un onglet, d'un article, d'une branche ; une minuterie ; sinon -1 */
    int x, y;                   /* un clic : en pixels, depuis le coin haut gauche de l'élément */
    int row, col;               /* une case, à partir de 0 ; -1 : toute la ligne, toute la colonne */
    const char *key;            /* une touche : "A", "Enter", "Ctrl+S" */
    const char *name;           /* le nom de la colonne, de la branche */
    int time;                   /* l'instant, en millisecondes depuis le départ du programme */
} UiEvent;

typedef void (*UiFunction)(const UiEvent *event);

/* --- La fenêtre -------------------------------------------------------------------------------------------------- */

/* Ouvre la fenêtre si elle ne l'est pas, puis appelle vos fonctions à chaque geste, jusqu'à ui_quit ou jusqu'à ce que
   l'utilisateur la ferme. Rend le code donné à ui_quit ; 0 si la fenêtre est fermée ; 3 si elle n'a pas pu s'ouvrir. */
int ui_run(void);
/* ui_run rend la main, avec ce code. */
void ui_quit(int code);

/* Pour garder la main dans votre propre boucle, au lieu de ui_run : ouvrir la fenêtre (1 ; 0 si elle ne s'ouvre pas),
   puis appeler ui_process à chaque tour, ou ui_wait, qui laisse passer ce nombre de millisecondes. Tous deux appellent
   vos fonctions pour ce qui est arrivé, et rendent 0 quand il faut finir : fenêtre fermée, ou ui_quit. */
int ui_open(void);
int ui_process(void);
int ui_wait(int milliseconds);
/* Ferme la fenêtre ; le programme continue sans elle. À la fin du programme, elle se ferme d'elle-même, ou attend qu'on la
   ferme : c'est un réglage de sa fiche, « À la fin ». */
void ui_close(void);

/* Appelle une fonction toutes les tant de millisecondes, tant que l'IHM s'exécute. Rend le numéro de la minuterie. */
int ui_every(int milliseconds, UiFunction function);
void ui_stop_timer(int timer);

/* --- La valeur d'un élément -------------------------------------------------------------------------------------- */

/* Toutes ces fonctions s'appellent quand on veut, d'où l'on veut : avant d'ouvrir la fenêtre, dans une de vos fonctions,
   dans un autre fil. Un nombre et un texte se convertissent l'un dans l'autre. */
double ui_get(int element);
int ui_get_int(int element);                        /* arrondi à l'entier le plus proche */
const char *ui_get_text(int element);               /* à recopier pour le garder : il vit le temps de quelques appels */
void ui_set(int element, double value);             /* un nombre, 1 ou 0, le rang d'un choix ; un point de plus d'un graphe déroulant */
void ui_set_text(int element, const char *text);    /* un texte ; le choix qui le porte ; ce qui est écrit sur un bouton, un titre */

/* Un tableau de nombres : une liste, la courbe d'un graphe, un point par courbe d'un graphe déroulant. */
void ui_set_array(int element, const double *values, int count);
int ui_get_array(int element, double *values, int count);    /* en copie « count » au plus, rend combien il y en a */
/* Une courbe d'un graphe, à partir de 0 ; count à 0 l'efface. ui_set_xy : d'un graphe XY. */
void ui_set_curve(int element, int curve, const double *y, int count);
void ui_set_xy(int element, int curve, const double *x, const double *y, int count);

/* Des lignes de texte : celles d'une liste ; les branches d'un arbre, "Moteur/Vitesse". ui_append en ajoute une à la fin
   d'une liste ou d'un texte, et garde les mille dernières : un journal. */
void ui_set_items(int element, const char *const *texts, int count);
void ui_append(int element, const char *text);

/* Les cases d'un tableur, à partir de 0. Écrire hors du tableau l'agrandit. */
double ui_get_cell(int element, int row, int col);
const char *ui_get_cell_text(int element, int row, int col);
void ui_set_cell(int element, int row, int col, double value);
void ui_set_cell_text(int element, int row, int col, const char *text);
void ui_set_table(int element, const double *values, int rows, int cols);    /* ligne après ligne */
int ui_rows(int element);
int ui_cols(int element);
void ui_resize(int element, int rows, int cols);

/* Une image : quatre octets par pixel (rouge, vert, bleu, opacité), ligne après ligne ; ou un fichier PNG, JPEG, BMP. */
void ui_set_image(int element, const unsigned char *pixels, int width, int height);
int ui_load_image(int element, const char *path);            /* 1, ou 0 si le fichier ne se lit pas */

/* --- Son aspect --------------------------------------------------------------------------------------------------- */

/* Un réglage de sa fiche, UI_PROP_... : un nombre, 1 ou 0, une couleur ("#c00000", "green"), un mot ("center"). */
void ui_set_prop(int element, int prop, double value);
void ui_set_prop_text(int element, int prop, const char *text);
double ui_get_prop(int element, int prop);
const char *ui_get_prop_text(int element, int prop);

void ui_show(int element);                  /* le montre ; ouvre une fenêtre */
void ui_hide(int element);                  /* le cache ; ferme une fenêtre */
void ui_enable(int element, int enabled);   /* 0 : grisé, il ne se règle plus */
void ui_focus(int element);                 /* lui donne le clavier */
void ui_front(int element);                 /* une fenêtre : devant les autres */
void ui_scroll(int element, int line);      /* une liste, un texte, un tableur : montre cette ligne ; -1 : la dernière */
void ui_clear(int element);                 /* efface un graphe, une liste, un texte, un tableur */
void ui_reset(int element);                 /* lui rend sa valeur de départ ; à ce qu'il contient ; UI_WINDOW : à tout */

/* Les écrans d'une IHM qui en a plusieurs : celui qu'elle montre, UI_SCREEN_... */
void ui_show_screen(int screen);
int ui_get_screen(void);

/* --- Des boîtes de dialogue --------------------------------------------------------------------------------------- */

void ui_message(const char *title, const char *text);
void ui_error(const char *title, const char *text);
int ui_confirm(const char *title, const char *text);         /* 1 : oui ; 0 : non, ou fermée */
int ui_prompt(const char *title, const char *text, char *buffer, int size);  /* 1 : validé ; buffer : le texte de départ, puis la réponse */
void ui_notify(const char *title, const char *text);         /* dans un coin de la fenêtre, sans attendre */

#ifdef __cplusplus
}

/* En C++, les mêmes noms prennent aussi un entier, un std::string et un std::vector. */
template <typename T, typename std::enable_if<std::is_arithmetic<T>::value, int>::type = 0>
inline void ui_set(int element, T value) { ui_set(element, static_cast<double>(value)); }
inline void ui_set(int element, const char *text) { ui_set_text(element, text); }
inline void ui_set(int element, const std::string &text) { ui_set_text(element, text.c_str()); }
inline void ui_set(int element, const std::vector<double> &values) { ui_set_array(element, values.data(), static_cast<int>(values.size())); }
inline void ui_set_text(int element, const std::string &text) { ui_set_text(element, text.c_str()); }
inline void ui_append(int element, const std::string &text) { ui_append(element, text.c_str()); }
inline void ui_set_cell_text(int element, int row, int col, const std::string &text) { ui_set_cell_text(element, row, col, text.c_str()); }
inline void ui_set_curve(int element, int curve, const std::vector<double> &y) { ui_set_curve(element, curve, y.data(), static_cast<int>(y.size())); }
inline void ui_set_xy(int element, int curve, const std::vector<double> &x, const std::vector<double> &y)
{
    ui_set_xy(element, curve, x.data(), y.data(), static_cast<int>(x.size() < y.size() ? x.size() : y.size()));
}
inline void ui_set_items(int element, const std::vector<std::string> &texts)
{
    std::vector<const char *> list;
    for (const std::string &text : texts) list.push_back(text.c_str());
    ui_set_items(element, list.data(), static_cast<int>(list.size()));
}
inline std::vector<double> ui_get_vector(int element)
{
    std::vector<double> values(static_cast<std::size_t>(ui_get_array(element, nullptr, 0)));
    const int count = ui_get_array(element, values.data(), static_cast<int>(values.size()));
    if (count >= 0 && static_cast<std::size_t>(count) < values.size()) values.resize(static_cast<std::size_t>(count));
    return values;
}
template <typename T, typename std::enable_if<std::is_arithmetic<T>::value, int>::type = 0>
inline void ui_set_prop(int element, int prop, T value) { ui_set_prop(element, prop, static_cast<double>(value)); }
inline void ui_set_prop(int element, int prop, const char *text) { ui_set_prop_text(element, prop, text); }
inline void ui_set_prop(int element, int prop, const std::string &text) { ui_set_prop_text(element, prop, text.c_str()); }
inline void ui_message(const std::string &title, const std::string &text) { ui_message(title.c_str(), text.c_str()); }
inline void ui_error(const std::string &title, const std::string &text) { ui_error(title.c_str(), text.c_str()); }
inline int ui_confirm(const std::string &title, const std::string &text) { return ui_confirm(title.c_str(), text.c_str()); }
inline void ui_notify(const std::string &title, const std::string &text) { ui_notify(title.c_str(), text.c_str()); }
inline bool ui_prompt(const std::string &title, const std::string &text, std::string &answer)
{
    std::vector<char> buffer(answer.begin(), answer.end());
    buffer.resize(buffer.size() + 65536, '\0');
    if (!ui_prompt(title.c_str(), text.c_str(), buffer.data(), static_cast<int>(buffer.size()))) return false;
    answer = buffer.data();
    return true;
}
#endif

#endif /* FILAIRE_UI_API */
