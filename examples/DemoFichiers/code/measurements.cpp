// measurements.cpp : écrit à la main, compilé et lié avec le code que Filaire génère.
#include "measurements.h"

#include <algorithm>
#include <sstream>

#include "vi_Carre.h"  // le VI « Carre » : void vi_Carre(double x, double& y)

namespace measurements {

double average(const std::vector<double>& values)
{
    if (values.empty()) return 0.0;
    double sum = 0.0;
    for (const double v : values) sum += v;
    return sum / static_cast<double>(values.size());
}

void normalize(std::vector<double>& values, double maximum)
{
    if (values.empty()) return;
    const auto bounds = std::minmax_element(values.begin(), values.end());
    const double lowest = *bounds.first;
    const double range = *bounds.second - lowest;
    for (double& v : values) v = range > 0.0 ? (v - lowest) / range * maximum : 0.0;
}

double energy(const std::vector<double>& values)
{
    double sum = 0.0;
    for (const double v : values) {
        double square = 0.0;
        vi_Carre(v, square);
        sum += square;
    }
    return sum;
}

std::string summary(const std::string& name, const std::vector<double>& values)
{
    std::ostringstream text;
    text << name << " : " << values.size() << " valeurs, moyenne " << average(values);
    return text.str();
}

}  // namespace measurements
