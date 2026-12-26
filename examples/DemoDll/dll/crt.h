/* crt.h — quelques fonctions de la bibliothèque C du système : msvcrt.dll sous Windows, libc.so.6 sous Linux.
   Filaire lit cet en-tête : chaque fonction cochée sur la page de la bibliothèque devient un bloc. */

/* Le quotient et le reste d'une division entière : une struct, qui devient le cluster « Div_t ». */
typedef struct {
    int quot;   /* le quotient */
    int rem;    /* le reste */
} div_t;

/* La longueur d'une chaîne, en octets (« é » en compte deux, en UTF-8). */
size_t strlen(const char* str);

/* La division entière de numer par denom. */
div_t div(int numer, int denom);

/* Copie au plus count caractères de source dans dest : dest est une sortie, de count caractères. */
char* strncpy(char* dest, const char* source, size_t count);

/* La valeur d'une variable d'environnement ; une chaîne vide si elle n'existe pas. */
char* getenv(const char* name);

/* La longueur d'une chaîne de caractères larges (wchar_t), en caractères. */
size_t wcslen(const wchar_t* str);

/* L'entier qui commence une chaîne. */
int atoi(const char* str);

/* Écrit dans la console : ses arguments variables (« ... ») n'en font pas un bloc. */
int printf(const char* format, ...);
