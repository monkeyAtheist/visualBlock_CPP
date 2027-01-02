#include "geometry.h"

#include <cmath>

namespace geometry {

double hypotenuse(double a, double b)
{
    return std::sqrt(a * a + b * b);
}

void rectangle(double width, double height, double* area, double* perimeter)
{
    *area = width * height;
    *perimeter = 2.0 * (width + height);
}

}  // namespace geometry
