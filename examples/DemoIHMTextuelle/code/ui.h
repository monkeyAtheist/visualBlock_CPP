/* ui.h, écrit par Filaire d'après l'IHM « principale » du projet « DemoIHMTextuelle ». Ne le modifiez pas : il est réécrit
   chaque fois qu'elle change. Vos sources l'incluent : #include "ui.h" */
#ifndef FILAIRE_UI_H
#define FILAIRE_UI_H

/* --- Les éléments de l'IHM ------------------------------------------------------------------------------------- */
enum {
    UI_WINDOW = 0,        /* la fenêtre, « Four de laboratoire » */
    UI_MAIN_MENU = 1,     /* une barre de menus : l'article choisi, UI_MAIN_MENU_... */
    UI_POWER = 2,         /* un interrupteur à levier, « Chauffe » : 1 ou 0 */
    UI_PROGRAM = 3,       /* une liste déroulante, « Programme » : le rang d'un choix, UI_PROGRAM_... */
    UI_SETPOINT = 4,      /* une glissière, « Consigne » : un nombre */
    UI_TEMPERATURE = 5,   /* un cadran, « Température » : un nombre */
    UI_HEATER = 6,        /* un voyant, « Résistance » : 1 ou 0 */
    UI_TREND = 7,         /* un graphe déroulant, « Consigne et température » : un nombre par courbe */
    UI_LOG = 8,           /* un tableur, « Journal » : un tableau de textes */
    UI_CLEAR = 9,         /* un bouton, « Effacer » : 1 ou 0 */
    UI_ABOUT = 10,        /* une fenêtre, « À propos » */
    UI_ABOUT_TEXT = 11,   /* un texte, « Un four simulé : une seconde à l'écran en vaut dix. » */
    UI_ABOUT_CLOSE = 12   /* un bouton d'écran, « Fermer » */
};

/* Les articles de UI_MAIN_MENU */
enum {
    UI_MAIN_MENU_QUIT = 0,        /* Quitter */
    UI_MAIN_MENU_OPEN_ABOUT = 1   /* À propos */
};

/* Les choix de UI_PROGRAM */
enum {
    UI_PROGRAM_MANUAL = 0,  /* Manuel */
    UI_PROGRAM_DRYING = 1,  /* Séchage, 60 °C */
    UI_PROGRAM_CURING = 2,  /* Polymérisation, 120 °C */
    UI_PROGRAM_BAKING = 3   /* Cuisson, 180 °C */
};

/* Les courbes de UI_TREND */
enum {
    UI_TREND_SETPOINT = 0,     /* Consigne */
    UI_TREND_TEMPERATURE = 1   /* Température */
};

/* --- Vos fonctions --------------------------------------------------------------------------------------------- */
/* L'IHM les appelle ; une source du projet les définit :
   void OnQuit(const UiEvent *event) { ... } */
#ifdef __cplusplus
extern "C" {
#endif
struct UiEvent;
void OnQuit(const struct UiEvent *event);      /* « Quitter » de « MainMenu » */
void OnAbout(const struct UiEvent *event);     /* « À propos » de « MainMenu » */
void OnPower(const struct UiEvent *event);     /* « Power », au changement */
void OnProgram(const struct UiEvent *event);   /* « Program », au changement */
void OnSetpoint(const struct UiEvent *event);  /* « Setpoint », au changement */
void OnClear(const struct UiEvent *event);     /* « Clear », au changement */
#ifdef __cplusplus
}
#endif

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

/* --- Les réglages d'un élément : ui_set_prop, ui_get_prop ------------------------------------------------------ */
enum {
    UI_PROP_X = 1,                /* Gauche */
    UI_PROP_Y = 2,                /* Haut */
    UI_PROP_WIDTH = 3,            /* Largeur */
    UI_PROP_HEIGHT = 4,           /* Hauteur */
    UI_PROP_TAB_ORDER = 5,        /* Rang de tabulation ; se lit seulement */
    UI_PROP_DIMMED = 6,           /* Grisé */
    UI_PROP_INVISIBLE = 7,        /* Invisible */
    UI_PROP_LABEL = 8,            /* Libellé */
    UI_PROP_HIDE_LABEL = 9,       /* Libellé caché */
    UI_PROP_LABEL_COLOR = 10,     /* Couleur du libellé */
    UI_PROP_TEXT = 11,            /* Texte */
    UI_PROP_ON_TEXT = 12,         /* Texte à vrai */
    UI_PROP_OFF_TEXT = 13,        /* Texte à faux */
    UI_PROP_HIDE_TEXT = 14,       /* Texte d'état caché */
    UI_PROP_ACTION = 15,          /* Action mécanique : "switch-press", "switch-release", "switc… */
    UI_PROP_COLOR = 16,           /* Couleur */
    UI_PROP_SHAPE = 17,           /* Contour : "round", "square" */
    UI_PROP_MIN = 18,             /* Minimum */
    UI_PROP_MAX = 19,             /* Maximum */
    UI_PROP_STEP = 20,            /* Pas */
    UI_PROP_UNIT = 21,            /* Unité */
    UI_PROP_DECIMALS = 22,        /* Décimales */
    UI_PROP_BASE = 23,            /* Base : "hex", "bin" */
    UI_PROP_UPDATE_ON = 24,       /* Prise en compte : "commit", "input" */
    UI_PROP_LINES = 25,           /* Lignes */
    UI_PROP_BROWSE = 26,          /* Parcourir : "open", "save", "folder", "none" ; se lit seulem… */
    UI_PROP_FILE_TYPES = 27,      /* Sortes de fichiers */
    UI_PROP_ROOT = 28,            /* Dossier de départ */
    UI_PROP_URL = 29,             /* Page */
    UI_PROP_LEAVE_ROOT = 30,      /* Aller ailleurs */
    UI_PROP_PICK = 31,            /* On y choisit : "file", "folder" */
    UI_PROP_DETAILS = 32,         /* Date et taille */
    UI_PROP_DIRECTION = 33,       /* Sens : "h", "v" */
    UI_PROP_READOUT = 34,         /* Valeur en chiffres */
    UI_PROP_SCALE = 35,           /* Graduations */
    UI_PROP_TICKS = 36,           /* Divisions */
    UI_PROP_PAINT = 37,           /* Remplissage : "value", "zones", "blend" */
    UI_PROP_LID = 38,             /* Couvercle : "open", "flat", "dome" */
    UI_PROP_MARK = 39,            /* Repère */
    UI_PROP_DIGIT_COUNT = 40,     /* Nombre de chiffres */
    UI_PROP_LEADING_ZEROS = 41,   /* Zéros devant */
    UI_PROP_UNLIT_SEGMENTS = 42,  /* Segments éteints */
    UI_PROP_DIAL = 43,            /* Affichage : "hands", "digits", "seven" */
    UI_PROP_SECONDS = 44,         /* Secondes */
    UI_PROP_DATE = 45,            /* Date */
    UI_PROP_NUMERALS = 46,        /* Chiffres du cadran */
    UI_PROP_FIT = 47,             /* Ajustement : "whole", "cover", "stretch", "real" */
    UI_PROP_SHARP = 48,           /* Pixels nets */
    UI_PROP_FIGURE = 49,          /* Forme : "rect", "ellipse", "triangle", "diamond", "hexagon",… */
    UI_PROP_POINTS_TO = 50,       /* Pointe : "up", "right", "down", "left" */
    UI_PROP_LINE_DIRECTION = 51,  /* Direction : "h", "v", "down", "up" */
    UI_PROP_LINE_ENDS = 52,       /* Pointes de flèche : "none", "end", "start", "both" */
    UI_PROP_LINE_WIDTH = 53,      /* Épaisseur du trait */
    UI_PROP_LINE_STYLE = 54,      /* Style du trait : "solid", "dash", "dot", "dashdot", "double" */
    UI_PROP_RELIEF = 55,          /* Relief : "flat", "raised", "sunken", "etched" */
    UI_PROP_SHADOW = 56,          /* Ombre */
    UI_PROP_ANGLE = 57,           /* Angle */
    UI_PROP_GRADIENT_COLOR = 58,  /* Dégradé vers */
    UI_PROP_HOLLOW = 59,          /* Sans fond */
    UI_PROP_DESIGN = 60,          /* Design : "ink", "soft", "relief", "desk", "neon" */
    UI_PROP_FONT_SIZE = 61,       /* Taille des lettres */
    UI_PROP_BOLD = 62,            /* Gras */
    UI_PROP_ITALIC = 63,          /* Italique */
    UI_PROP_FONT = 64,            /* Police */
    UI_PROP_TEXT_COLOR = 65,      /* Couleur des lettres */
    UI_PROP_FILL_COLOR = 66,      /* Couleur du fond */
    UI_PROP_BORDER_COLOR = 67,    /* Couleur de la bordure */
    UI_PROP_BORDER_WIDTH = 68,    /* Épaisseur de la bordure */
    UI_PROP_RADIUS = 69,          /* Arrondi */
    UI_PROP_ALIGN = 70,           /* Alignement : "left", "center", "right" */
    UI_PROP_X_LABEL = 71,         /* Nom de l'axe X */
    UI_PROP_Y_LABEL = 72,         /* Nom de l'axe Y */
    UI_PROP_Y_MIN = 73,           /* Y minimum */
    UI_PROP_Y_MAX = 74,           /* Y maximum */
    UI_PROP_X_MIN = 75,           /* X minimum */
    UI_PROP_X_MAX = 76,           /* X maximum */
    UI_PROP_X_START = 77,         /* Origine de X */
    UI_PROP_X_STEP = 78,          /* Pas de X */
    UI_PROP_PLOT = 79,            /* Tracé : "line", "points", "both" */
    UI_PROP_HISTORY = 80,         /* Historique ; se lit seulement */
    UI_PROP_X_MODE = 81,          /* Axe X : "index", "time" */
    UI_PROP_SQUARE = 82,          /* Repère orthonormé */
    UI_PROP_CURVE_NAMES = 83,     /* Noms des courbes */
    UI_PROP_IMAGE_FILE = 84,      /* Fichier */
    UI_PROP_ALT_TEXT = 85,        /* Texte de remplacement */
    UI_PROP_HTML = 86,            /* HTML */
    UI_PROP_LEADS_TO = 87,        /* Mène à */
    UI_PROP_CONTAINER = 88,       /* Dans ; se lit seulement */
    UI_PROP_PAGE = 89,            /* Onglet ; se lit seulement */
    UI_PROP_TAB_BAR = 90,         /* Barre d'onglets : "top", "bottom", "left", "right", "none" */
    UI_PROP_DOCK = 91,            /* Bord : "top", "bottom", "left", "right" ; se lit seulement */
    UI_PROP_HEADER = 92,          /* Titres des colonnes */
    UI_PROP_ROW_NUMBERS = 93,     /* Rang des lignes */
    UI_PROP_STRIPES = 94,         /* Lignes rayées */
    UI_PROP_ADD_ROWS = 95,        /* Ajouter des lignes */
    UI_PROP_FOLLOW = 96,          /* Suivre la fin */
    UI_PROP_SEPARATOR = 97,       /* Séparateur */
    UI_PROP_UNFOLDED = 98,        /* Tout ouvert */
    UI_PROP_PARENT = 99,          /* Dépend de ; se lit seulement */
    UI_PROP_OPEN = 100,           /* Ouverte */
    UI_PROP_MODAL = 101,          /* Modale ; se lit seulement */
    UI_PROP_CLOSABLE = 102,       /* Croix ; se lit seulement */
    UI_PROP_MOVABLE = 103,        /* Se déplace ; se lit seulement */
    UI_PROP_RESIZABLE = 104,      /* Se redimensionne ; se lit seulement */
    UI_PROP_ALWAYS_ON_TOP = 105   /* Toujours devant ; se lit seulement */
};

#endif /* FILAIRE_UI_H */
