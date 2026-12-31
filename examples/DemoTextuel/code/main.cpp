// DemoTextuel : un projet sans diagramme, écrit en C++ et en C. Ses fichiers se rangent dans des dossiers, et son main()
// est celui-ci.
//
//     DemoTextuel                      lit code/data/temperatures.csv
//     DemoTextuel mesures.csv 10       un autre fichier, et dix barres à l'histogramme
//
// Dans Filaire, ces arguments s'écrivent au-dessus de la console.

#include "display/console.h"
#include "display/histogram.h"
#include "measurements/reader.h"
#include "measurements/statistics.h"

#include <cstdlib>
#include <exception>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

namespace {

void printLine(const char* label, double value, const std::string& suffix = "")
{
    std::cout << "  " << label << std::fixed << std::setprecision(1) << std::setw(6) << value << " °C" << suffix << "\n";
}

}  // namespace

int main(int argc, char* argv[])
{
    display::useUtf8();
    const std::string path = argc > 1 ? argv[1] : "code/data/temperatures.csv";
    const int bars = argc > 2 ? std::atoi(argv[2]) : 6;

    try {
        const std::vector<measurements::Reading> readings = measurements::read(path);
        std::vector<double> values;
        for (const measurements::Reading& reading : readings) values.push_back(reading.value);
        const measurements::Summary summary = measurements::summarize(values);

        std::cout << readings.size() << " relevés lus dans " << path << "\n\n";
        printLine("minimum    ", summary.minimum, " à " + readings[summary.minimumIndex].time);
        printLine("maximum    ", summary.maximum, " à " + readings[summary.maximumIndex].time);
        printLine("moyenne    ", summary.mean);
        printLine("écart type ", summary.deviation);
        std::cout << "\n";
        histogram(values.data(), values.size(), bars, 40);
    } catch (const std::exception& error) {
        std::cerr << error.what() << "\n";
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
