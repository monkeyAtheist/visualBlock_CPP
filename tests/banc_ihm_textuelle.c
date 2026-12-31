/* banc_ihm_textuelle.c : le programme en C89 que tests/test_ihm_textuelle.py met sous l'IHM « BANC ». Son premier argument dit
   la scène à jouer ; ce qu'il écrit sur sa sortie est ce que l'essai lit. */
#include "ui.h"
#include <locale.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int calls = 0;
static int ticks = 0;
static int nested = 0;
static char scene[32];

static int playing(const char *name) { return strcmp(scene, name) == 0; }

/* --- Ce que l'IHM appelle ----------------------------------------------------------------------------------------- */

static void said(const char *who, const UiEvent *event)
{
    printf("%s %d %d v=%g/%g t=<%s>/<%s> i=%d x=%d,%d c=%d,%d k=<%s> n=<%s>\n", who, event->element, event->kind, event->value, event->old_value, event->text, event->old_text, event->item,
           event->x, event->y, event->row, event->col, event->key, event->name);
    ++calls;
}

void OnAny(const UiEvent *event) { said("any", event); }

void OnMode(const UiEvent *event)
{
    said("mode", event);
    if (event->item == UI_MODE_MANUAL) ui_enable(UI_SPEED, 1);
    else ui_enable(UI_SPEED, 0);
}

void OnQuit(const UiEvent *event)
{
    said("quit", event);
    ui_quit(7);
}

void OnClose(const UiEvent *event) { said("close", event); }

void OnGo(const UiEvent *event)
{
    said("go", event);
    if (playing("dialogs")) {
        char answer[8];
        int ok;
        strcpy(answer, "abc");
        ui_message("Titre", "Un message");
        printf("confirm %d\n", ui_confirm("Titre", "Continuer ?"));
        ok = ui_prompt("Titre", "Votre nom ?", answer, (int)sizeof answer);
        printf("prompt %d <%s>\n", ok, answer);
        ui_error("Titre", "Une erreur");
        ui_notify("Titre", "Un avis");
        printf("end\n");
    } else if (playing("modal")) {
        /* Une fenêtre modale : la fonction garde la main, et vos fonctions sont toujours appelées. */
        nested = 1;
        ui_show(UI_SETTINGS);
        while (nested && ui_wait(20)) continue;
        printf("modal end %d\n", nested);
    }
}

void OnFast(const UiEvent *event)
{
    said("fast", event);
    nested = 0;
    ui_hide(UI_SETTINGS);
}

static void on_tick(const UiEvent *event)
{
    printf("tick %d %d %d\n", event->element, event->kind, event->item);
    if (++ticks == 3) {
        ui_stop_timer(event->item);
        ui_quit(ticks);
    }
}

/* --- Les scènes ---------------------------------------------------------------------------------------------------- */

/* Sans fenêtre : ce que valent les éléments, et ce qu'on y écrit. */
static void values(void)
{
    static const char *const names[] = {"un", "deux", "trois"};
    static const double numbers[] = {1.5, -2.0, 1e10};
    static const double table[] = {1, 2, 3, 4, 5, 6};
    double back[2];
    int k;
    printf("start %g %g %d %g %g %d %d <%s> <%s> <%s>\n", ui_get(UI_GO), ui_get(UI_POWER), ui_get_int(UI_SPEED), ui_get(UI_LEVEL), ui_get(UI_AMOUNT), ui_get_int(UI_COUNT), ui_get_int(UI_MODE),
           ui_get_text(UI_MODE), ui_get_text(UI_NAME), ui_get_text(UI_GO));
    /* Un nombre et un texte se convertissent l'un dans l'autre. */
    ui_set(UI_READY, 2);
    ui_set(UI_SPEED, 41.6);
    ui_set(UI_LEVEL, 0.1);
    ui_set_text(UI_AMOUNT, "3,25 V");
    ui_set_text(UI_COUNT, "-7");
    ui_set_text(UI_MODE, "Très lent");
    ui_set(UI_NAME, 12.5);
    ui_set_text(UI_POWER, "non");
    ui_set_text(UI_GO, "Encore");
    ui_set_text(UI_TITLE, "Un titre");
    printf("set %g %d %s %g %d %d <%s> %g %g <%s> <%s>\n", ui_get(UI_READY), ui_get_int(UI_SPEED), ui_get_text(UI_LEVEL), ui_get(UI_AMOUNT), ui_get_int(UI_COUNT), ui_get_int(UI_MODE), ui_get_text(UI_NAME),
           ui_get(UI_NAME), ui_get(UI_POWER), ui_get_text(UI_GO), ui_get_text(UI_TITLE));
    ui_set(UI_COUNT, 1e300);
    printf("round %d %d %d", ui_get_int(UI_COUNT), (ui_set(UI_LEVEL, -2.5), ui_get_int(UI_LEVEL)), (ui_set(UI_LEVEL, 0.0 / ui_get(UI_POWER)), ui_get_int(UI_LEVEL)));
    ui_set(UI_LEVEL, -0.0);
    printf(" <%s>\n", ui_get_text(UI_LEVEL));
    /* Des lignes. */
    ui_set_items(UI_LINES, names, 3);
    ui_append(UI_LINES, "quatre");
    ui_set_cell_text(UI_LINES, 5, 0, "six");
    printf("lines %d <%s> <%s> <%s>\n", ui_rows(UI_LINES), ui_get_cell_text(UI_LINES, 3, 0), ui_get_cell_text(UI_LINES, 4, 0), ui_get_text(UI_LINES));
    ui_set_text(UI_LOG, "a");
    for (k = 0; k < 1500; ++k) ui_append(UI_LOG, "b");
    ui_append(UI_LOG, "c");
    printf("log %d <%.3s> <%s>\n", ui_rows(UI_LOG), ui_get_text(UI_LOG), ui_get_text(UI_LOG) + strlen(ui_get_text(UI_LOG)) - 3);
    ui_set_array(UI_NUMBERS, numbers, 3);
    ui_set_cell(UI_NUMBERS, 1, 0, 8);
    k = ui_get_array(UI_NUMBERS, back, 2);
    printf("numbers %d %g %g <%s>\n", k, back[0], back[1], ui_get_cell_text(UI_NUMBERS, 2, 0));
    ui_resize(UI_NUMBERS, 1, 9);
    printf("shorter %d\n", ui_rows(UI_NUMBERS));
    /* Des courbes. */
    ui_set_array(UI_TREND, numbers, 2);
    ui_set_curve(UI_TREND, 1, numbers, 3);
    printf("trend %d", ui_get_array(UI_TREND, back, 2));
    printf(" %g %g\n", back[0], back[1]);
    ui_set_curve(UI_WAVE, 2, numbers, 3);
    ui_set_curve(UI_WAVE, 0, numbers, 1);
    printf("wave %d %d", ui_rows(UI_WAVE), ui_cols(UI_WAVE));
    ui_set_curve(UI_WAVE, 2, NULL, 0);
    printf(" %d %d\n", ui_rows(UI_WAVE), ui_cols(UI_WAVE));
    ui_set_xy(UI_ORBIT, 0, numbers, table, 3);
    printf("orbit %d\n", ui_rows(UI_ORBIT));
    /* Des tableurs : écrire hors du tableau l'agrandit ; ses lignes gardent la même longueur. */
    ui_set_table(UI_SHEET, table, 2, 3);
    ui_set_cell(UI_SHEET, 3, 0, 9.5);
    ui_set_cell_text(UI_SHEET, 0, 0, "7,5");
    printf("sheet %d %d %g %g %g <%s> %g\n", ui_rows(UI_SHEET), ui_cols(UI_SHEET), ui_get_cell(UI_SHEET, 0, 0), ui_get_cell(UI_SHEET, 1, 2), ui_get_cell(UI_SHEET, 2, 2), ui_get_cell_text(UI_SHEET, 3, 0),
           ui_get_cell(UI_SHEET, 9, 9));
    ui_set_table(UI_GRID, table, 1, 2);
    ui_set_cell_text(UI_GRID, 1, 2, "é");
    ui_set_cell(UI_GRID, 0, 1, 0.25);
    ui_resize(UI_GRID, 2, 4);
    printf("grid %d %d <%s> <%s> <%s> %g\n", ui_rows(UI_GRID), ui_cols(UI_GRID), ui_get_cell_text(UI_GRID, 0, 0), ui_get_cell_text(UI_GRID, 0, 1), ui_get_cell_text(UI_GRID, 1, 2), ui_get_cell(UI_GRID, 0, 1));
    ui_clear(UI_SHEET);
    ui_clear(UI_GRID);
    ui_clear(UI_LINES);
    ui_clear(UI_NAME);
    printf("clear %d %d %d <%s>\n", ui_rows(UI_SHEET), ui_rows(UI_GRID), ui_rows(UI_LINES), ui_get_text(UI_NAME));
    /* Des articles, des onglets, des branches, des écrans. */
    printf("ranks %d %d %d", ui_get_int(UI_MENU), ui_get_int(UI_PAGES), ui_get_int(UI_TOPICS));
    ui_set(UI_PAGES, UI_PAGES_ADVANCED);
    ui_set(UI_TOPICS, UI_TOPICS_SPEED);
    printf(" %d <%s> %d <%s>", ui_get_int(UI_PAGES), ui_get_text(UI_PAGES), ui_get_int(UI_TOPICS), ui_get_text(UI_TOPICS));
    ui_set_items(UI_FILES, names, 3);
    ui_set_text(UI_FILES, "deux");
    printf(" %d", ui_get_int(UI_FILES));
    ui_show_screen(UI_SCREEN_SETUP);
    printf(" %d\n", ui_get_screen());
    /* Rendre leur valeur de départ. */
    ui_set(UI_DEPTH, 9);
    ui_set(UI_FLAG, 0);
    ui_set(UI_SPEED, 1);
    ui_reset(UI_BOX);
    printf("reset %g %g %g", ui_get(UI_DEPTH), ui_get(UI_FLAG), ui_get(UI_SPEED));
    ui_reset(UI_SPEED);
    printf(" %g", ui_get(UI_SPEED));
    ui_set(UI_COUNT, 5);
    ui_reset(UI_WINDOW);
    printf(" %g <%s> %d\n", ui_get(UI_COUNT), ui_get_text(UI_NAME), ui_get_int(UI_PAGES));
}

/* Ce qu'on demande de travers : rien ne se passe, et c'est dit. */
static void misuse(void)
{
    static const double one = 1;
    static const unsigned char dot[4] = {1, 2, 3, 4};
    ui_set(99, 1);
    ui_set(99, 1);
    ui_get(UI_WINDOW);
    ui_get(UI_LINE);
    ui_set(UI_MODE, 9);
    ui_set_text(UI_MODE, "Rien");
    ui_set(UI_SHEET, 1);
    ui_set_array(UI_SPEED, &one, 1);
    ui_set_array(UI_ORBIT, &one, 1);
    ui_set_curve(UI_TREND, 2, &one, 1);
    ui_set_curve(UI_LEVEL, 0, &one, 1);
    ui_set_xy(UI_WAVE, 0, &one, &one, 1);
    ui_set_cell(UI_SPEED, 0, 0, 1);
    ui_set_cell(UI_SHEET, -1, 0, 1);
    ui_set_cell(UI_SHEET, 2000000, 0, 1);
    ui_set_table(UI_LINES, &one, 1, 1);
    ui_set_items(UI_TOPICS, NULL, 0);
    ui_append(UI_SPEED, "x");
    ui_set_prop(UI_LINE, UI_PROP_MAX, 1);
    ui_set_prop(UI_SPEED, 9999, 1);
    ui_set_prop_text(UI_SPEED, UI_PROP_TEXT_COLOR, "vermillon");
    ui_set_prop_text(UI_TITLE, UI_PROP_ALIGN, "milieu");
    ui_set_prop(UI_TREND, UI_PROP_HISTORY, 3);
    ui_front(UI_SPEED);
    ui_scroll(UI_SPEED, 1);
    ui_clear(UI_SPEED);
    ui_reset(UI_LINE);
    ui_set_image(UI_SPEED, dot, 1, 1);
    ui_load_image(UI_CAMERA, "absente.png");
    ui_show_screen(9);
    ui_every(10, NULL);
    ui_prompt("a", "b", NULL, 0);
    printf("done %d %d %d\n", ui_get_int(UI_MODE), ui_rows(UI_SHEET), ui_load_image(UI_CAMERA, "absente.png"));
}

/* L'aspect d'un élément : ce qu'il est dans l'éditeur, puis ce qu'on y change. */
static void props(void)
{
    printf("drawn %g %g %g <%s> %g <%s>\n", ui_get_prop(UI_SPEED, UI_PROP_MIN), ui_get_prop(UI_SPEED, UI_PROP_MAX), ui_get_prop(UI_SPEED, UI_PROP_WIDTH), ui_get_prop_text(UI_SPEED, UI_PROP_LABEL),
           ui_get_prop(UI_SPEED, UI_PROP_DIMMED), ui_get_prop_text(UI_NAME, UI_PROP_TEXT_COLOR));
    ui_set_prop(UI_SPEED, UI_PROP_MAX, 250);
    ui_set_prop_text(UI_SPEED, UI_PROP_LABEL, "Vitesse");
    ui_set_prop(UI_NAME, UI_PROP_TEXT_COLOR, 0xC00000);
    ui_set_prop_text(UI_TITLE, UI_PROP_ALIGN, "center");
    ui_enable(UI_SPEED, 0);
    ui_hide(UI_LEVEL);
    printf("set %g <%s> <%s> %g <%s> %g %g\n", ui_get_prop(UI_SPEED, UI_PROP_MAX), ui_get_prop_text(UI_SPEED, UI_PROP_LABEL), ui_get_prop_text(UI_NAME, UI_PROP_TEXT_COLOR),
           ui_get_prop(UI_NAME, UI_PROP_TEXT_COLOR), ui_get_prop_text(UI_TITLE, UI_PROP_ALIGN), ui_get_prop(UI_SPEED, UI_PROP_DIMMED), ui_get_prop(UI_LEVEL, UI_PROP_INVISIBLE));
    ui_show(UI_LEVEL);
    ui_enable(UI_SPEED, 1);
    ui_set_prop_text(UI_NAME, UI_PROP_TEXT_COLOR, "");
    printf("back <%s> %g %g\n", ui_get_prop_text(UI_NAME, UI_PROP_TEXT_COLOR), ui_get_prop(UI_SPEED, UI_PROP_DIMMED), ui_get_prop(UI_LEVEL, UI_PROP_INVISIBLE));
}

/* Sa propre boucle, au lieu de ui_run. */
static int loop(void)
{
    int turns = 0;
    if (!ui_open()) return 9;
    printf("open\n");
    while (ui_wait(5)) {
        ++turns;
        if (calls == 2) {
            ui_close();
            break;
        }
    }
    printf("closed %d %d %d %d\n", turns > 0, ui_process(), ui_open(), ui_get_int(UI_SPEED));
    return 4;
}

int main(int argc, char **argv)
{
    static const double points[] = {1, 2, 3};
    static const unsigned char pixels[] = {255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 9, 9, 9, 128};
    int code;
    setvbuf(stdout, NULL, _IONBF, 0);
    strncpy(scene, argc > 1 ? argv[1] : "run", sizeof scene - 1);
    if (playing("values")) {
        values();
        return 0;
    }
    if (playing("misuse")) {
        misuse();
        return 0;
    }
    if (playing("props")) {
        props();
        return ui_run();
    }
    if (playing("loop")) return loop();
    if (playing("french")) printf("%s %f\n", setlocale(LC_ALL, "fr_FR.UTF-8") ? "fr" : "-", 1.5);
    if (playing("timers")) printf("timer %d\n", ui_every(30, on_tick));
    if (playing("draw") || playing("french")) {
        /* Avant d'ouvrir la fenêtre : elle montrera tout, points d'un graphe déroulant compris. */
        ui_set(UI_LEVEL, 0.75);
        ui_set_curve(UI_TREND, 0, points, 3);
        ui_set_curve(UI_TREND, 1, points, 1);
        ui_set_curve(UI_WAVE, 0, points, 3);
        ui_set_xy(UI_ORBIT, 0, points, points, 2);
        ui_set_image(UI_CAMERA, pixels, 2, 2);
        ui_append(UI_LINES, "première");
        ui_set_table(UI_SHEET, points, 1, 3);
        ui_set_prop(UI_SPEED, UI_PROP_MAX, 12.5);
        ui_show(UI_SETTINGS);
        ui_show_screen(UI_SCREEN_SETUP);
    }
    if (playing("quit")) ui_quit(5);
    code = ui_run();
    printf("run %d\n", code);
    if (playing("again")) {
        /* La fenêtre fermée ne se rouvre pas ; le programme, lui, continue. */
        ui_set(UI_SPEED, 3);
        printf("after %d %d %d\n", ui_run(), ui_process(), ui_get_int(UI_SPEED));
        ui_message("Titre", "Sans fenêtre");
        printf("confirm %d\n", ui_confirm("Titre", "Sans fenêtre ?"));
    }
    return code;
}
