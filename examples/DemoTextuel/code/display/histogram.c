#include "histogram.h"

#include <stdio.h>

enum { MAX_BINS = 40 };

static int clamp(int value, int minimum, int maximum)
{
    return value < minimum ? minimum : value > maximum ? maximum : value;
}

void histogram(const double *values, size_t count, int bins, int width)
{
    int counts[MAX_BINS] = {0};
    double low, high, step;
    int largest = 1;
    size_t k;
    int i;

    if (count == 0) return;
    bins = clamp(bins, 1, MAX_BINS);

    low = high = values[0];
    for (k = 1; k < count; ++k) {
        if (values[k] < low) low = values[k];
        if (values[k] > high) high = values[k];
    }
    step = (high - low) / bins;

    for (k = 0; k < count; ++k) {
        i = step > 0 ? clamp((int)((values[k] - low) / step), 0, bins - 1) : 0;
        if (++counts[i] > largest) largest = counts[i];
    }

    for (i = 0; i < bins; ++i) {
        const int length = counts[i] * width / largest;
        int n;
        printf("  %5.1f à %5.1f |", low + i * step, low + (i + 1) * step);
        for (n = 0; n < length; ++n) putchar('#');
        printf(" %d\n", counts[i]);
    }
}
