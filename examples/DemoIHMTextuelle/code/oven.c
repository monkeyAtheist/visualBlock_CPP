/* oven.c : un four simulé. La résistance le chauffe, la pièce le refroidit ; un thermostat allume et éteint la résistance. */
#include "oven.h"

static const double ROOM = 20.0;            /* la pièce, °C */
static const double POWER = 1.6;            /* ce que gagne le four quand il chauffe, °C par seconde */
static const double LOSS = 0.005;           /* ce qu'il perd, par seconde et par °C au-dessus de la pièce */
static const double HYSTERESIS = 0.5;       /* de part et d'autre de la consigne, °C */

void oven_init(Oven *oven)
{
    oven->temperature = ROOM;
    oven->setpoint = ROOM;
    oven->on = 0;
    oven->heating = 0;
}

void oven_step(Oven *oven, double seconds)
{
    if (!oven->on || oven->temperature > oven->setpoint + HYSTERESIS) oven->heating = 0;
    else if (oven->temperature < oven->setpoint - HYSTERESIS) oven->heating = 1;

    oven->temperature += seconds * ((oven->heating ? POWER : 0.0) - LOSS * (oven->temperature - ROOM));
}

int oven_ready(const Oven *oven)
{
    const double gap = oven->temperature - oven->setpoint;
    return oven->on && gap > -2.0 && gap < 2.0;
}
