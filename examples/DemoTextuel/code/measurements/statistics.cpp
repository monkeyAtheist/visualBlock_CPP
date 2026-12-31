#include "statistics.h"

#include <algorithm>
#include <cmath>
#include <numeric>

namespace measurements {

Summary summarize(const std::vector<double>& values)
{
    Summary summary;
    if (values.empty()) return summary;

    const auto bounds = std::minmax_element(values.begin(), values.end());
    summary.minimum = *bounds.first;
    summary.maximum = *bounds.second;
    summary.minimumIndex = static_cast<std::size_t>(bounds.first - values.begin());
    summary.maximumIndex = static_cast<std::size_t>(bounds.second - values.begin());

    const double count = static_cast<double>(values.size());
    summary.mean = std::accumulate(values.begin(), values.end(), 0.0) / count;
    double squares = 0;
    for (const double value : values) squares += (value - summary.mean) * (value - summary.mean);
    summary.deviation = std::sqrt(squares / count);
    return summary;
}

}  // namespace measurements
