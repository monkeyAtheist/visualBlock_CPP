/* DemoIHMTextuelle : un four de laboratoire, en C, et son IHM.
 *
 * L'IHM se dessine dans l'onglet « IHM » du projet. L'outil en tire ui.h : une constante par élément (UI_SETPOINT), le
 * prototype de chaque fonction que l'IHM appelle (OnSetpoint), et de quoi lire et écrire les éléments (ui_get, ui_set).
 * Ces fonctions sont ici. Le four lui-même, dans oven.c, ne sait rien de l'IHM.
 */
#include "ui.h"

#include <stdio.h>

#include "oven.h"

enum { PERIOD = 100 };                      /* le four avance d'un pas toutes les 100 ms… */
static const double SPEED = 10.0;           /* … et une seconde à l'écran en vaut dix */
enum { LOG_TEMPERATURE, LOG_EVENT };        /* les colonnes du journal */

static Oven oven;
static int ready;                           /* la consigne est atteinte, et le journal l'a dit */

/* Une ligne de plus au journal. */
static void Say(const char *event)
{
    const int row = ui_rows(UI_LOG);
    char temperature[16];
    snprintf(temperature, sizeof temperature, "%.0f °C", oven.temperature);
    ui_set_cell_text(UI_LOG, row, LOG_TEMPERATURE, temperature);
    ui_set_cell_text(UI_LOG, row, LOG_EVENT, event);
}

static void ChangeSetpoint(double setpoint)
{
    oven.setpoint = setpoint;
    ready = 0;
}

/* --- Ce que l'IHM appelle ----------------------------------------------------------------------------------------- */

/* L'utilisateur a réglé « Chauffe ». */
void OnPower(const UiEvent *event)
{
    oven.on = event->value != 0;
    ready = 0;
    Say(oven.on ? "Le four chauffe." : "Le four est arrêté.");
}

/* L'utilisateur a réglé « Consigne » : ce n'est plus celle d'un programme. */
void OnSetpoint(const UiEvent *event)
{
    ChangeSetpoint(event->value);
    ui_set(UI_PROGRAM, UI_PROGRAM_MANUAL);
}

/* L'utilisateur a réglé « Programme ». */
void OnProgram(const UiEvent *event)
{
    switch (event->item) {
    case UI_PROGRAM_DRYING: ChangeSetpoint(60); break;
    case UI_PROGRAM_CURING: ChangeSetpoint(120); break;
    case UI_PROGRAM_BAKING: ChangeSetpoint(180); break;
    default: return;                        /* « Manuel » garde la consigne */
    }
    ui_set(UI_SETPOINT, oven.setpoint);
    Say(event->text);
}

/* L'utilisateur a réglé « Effacer » : un bouton, et il vient de le relâcher. */
void OnClear(const UiEvent *event)
{
    (void)event;
    ui_clear(UI_TREND);
    ui_clear(UI_LOG);
}

/* L'utilisateur a choisi « Quitter » dans « Four ». */
void OnQuit(const UiEvent *event)
{
    (void)event;
    if (!oven.on || ui_confirm("Quitter", "Le four chauffe encore. Quitter quand même ?")) ui_quit(0);
}

/* L'utilisateur a choisi « À propos » dans « Aide ». */
void OnAbout(const UiEvent *event)
{
    (void)event;
    ui_show(UI_ABOUT);                      /* une fenêtre, dessinée comme le reste */
}

/* --- Le programme -------------------------------------------------------------------------------------------------- */

/* La minuterie : le four avance d'un pas, et l'IHM le montre. */
static void OnTimer(const UiEvent *event)
{
    double points[2];
    (void)event;
    oven_step(&oven, SPEED * PERIOD / 1000.0);

    ui_set(UI_TEMPERATURE, oven.temperature);
    ui_set(UI_HEATER, oven.heating);
    points[UI_TREND_SETPOINT] = oven.setpoint;
    points[UI_TREND_TEMPERATURE] = oven.temperature;
    ui_set_array(UI_TREND, points, 2);

    if (oven_ready(&oven) && !ready) {
        ready = 1;
        Say("La consigne est atteinte.");
    }
}

int main(void)
{
    oven_init(&oven);
    oven.setpoint = ui_get(UI_SETPOINT);    /* 60 °C : ce que dit sa fiche, « Au départ » */
    ui_every(PERIOD, OnTimer);
    return ui_run();                        /* jusqu'à ui_quit, ou la fenêtre fermée */
}
