#include "reader.h"

#include <fstream>
#include <sstream>
#include <stdexcept>

namespace measurements {

std::vector<Reading> read(const std::string& path)
{
    std::ifstream file(path);
    if (!file) throw std::runtime_error("Le fichier « " + path + " » ne s'ouvre pas.");

    std::vector<Reading> readings;
    std::string line;
    std::getline(file, line);   // les titres des colonnes
    for (int row = 2; std::getline(file, line); ++row) {
        if (!line.empty() && line.back() == '\r') line.pop_back();   // un fichier de Windows, lu ailleurs
        if (line.empty()) continue;

        const std::string::size_type separator = line.find(';');
        std::string number = separator == std::string::npos ? "" : line.substr(separator + 1);
        const std::string::size_type comma = number.find(',');
        if (comma != std::string::npos) number[comma] = '.';

        Reading reading;
        reading.time = line.substr(0, separator);
        std::istringstream parser(number);
        if (!(parser >> reading.value)) throw std::runtime_error(path + ", ligne " + std::to_string(row) + " : « " + line + " » n'est pas un relevé.");
        readings.push_back(reading);
    }
    if (readings.empty()) throw std::runtime_error("Le fichier « " + path + " » n'a aucun relevé.");
    return readings;
}

}  // namespace measurements
