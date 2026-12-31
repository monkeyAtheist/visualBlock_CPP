/* oven.h : le four, sans rien de son IHM. */
#ifndef OVEN_H
#define OVEN_H

typedef struct {
    double temperature;     /* °C */
    double setpoint;        /* °C */
    int on;                 /* l'interrupteur « Chauffe » */
    int heating;            /* la résistance chauffe */
} Oven;

void oven_init(Oven *oven);
/* Le four, tant de secondes plus tard. */
void oven_step(Oven *oven, double seconds);
/* 1 si la température est à moins de 2 °C de la consigne. */
int oven_ready(const Oven *oven);

#endif
