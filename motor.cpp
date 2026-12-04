#include <cctype>
#include <cerrno>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

namespace {

/**
 * Elimina espacios en blanco al inicio y al final de una cadena.
 */
std::string trim(const std::string& text) {
    size_t start = 0;
    while (start < text.size() &&
           std::isspace(static_cast<unsigned char>(text[start]))) {
        ++start;
    }

    size_t end = text.size();
    while (end > start &&
           std::isspace(static_cast<unsigned char>(text[end - 1]))) {
        --end;
    }

    return text.substr(start, end - start);
}

/**
 * Convierte una cadena a double validando que sea un número decimal finito
 * sin caracteres sobrantes ni valores NaN/Inf.
 */
bool parseFiniteDouble(const std::string& raw, double& outValue) {
    const std::string cleaned = trim(raw);
    if (cleaned.empty()) {
        return false;
    }

    // Rechazar literales hexadecimales (ej. 0x10) que strtod acepta por defecto.
    size_t prefixIdx = (cleaned[0] == '+' || cleaned[0] == '-') ? 1 : 0;
    if (cleaned.size() >= prefixIdx + 2 && cleaned[prefixIdx] == '0' &&
        (cleaned[prefixIdx + 1] == 'x' || cleaned[prefixIdx + 1] == 'X')) {
        return false;
    }

    errno = 0;
    char* endPtr = nullptr;
    const double parsed = std::strtod(cleaned.c_str(), &endPtr);

    if (endPtr == cleaned.c_str() || *endPtr != '\0') {
        return false;
    }
    if (errno == ERANGE || !std::isfinite(parsed)) {
        return false;
    }

    // Normalizar -0.0 a 0.0 para mantener salidas limpias.
    outValue = (parsed == 0.0) ? 0.0 : parsed;
    return true;
}

/**
 * Divide una línea CSV por comas conservando campos vacíos (incluyendo coma final).
 */
std::vector<std::string> splitCsvLine(const std::string& line) {
    std::vector<std::string> fields;
    size_t start = 0;

    while (true) {
        const size_t commaPos = line.find(',', start);
        if (commaPos == std::string::npos) {
            fields.push_back(line.substr(start));
            break;
        }
        fields.push_back(line.substr(start, commaPos - start));
        start = commaPos + 1;
    }

    return fields;
}

/**
 * Lee y valida la matriz de potencias (en W) desde el archivo CSV de entrada.
 * Rechaza archivos inaccesibles, vacíos, no rectangulares, con texto/NaN/Inf o valores < 0.
 */
bool readPowerMatrix(const std::string& inputPath,
                     std::vector<std::vector<double>>& matrix) {
    std::ifstream inputFile(inputPath);
    if (!inputFile.is_open()) {
        std::cerr << "Error: no se pudo abrir el archivo CSV de entrada: "
                  << inputPath << '\n';
        return false;
    }

    std::string line;
    size_t lineNumber = 0;
    size_t expectedCols = 0;

    while (std::getline(inputFile, line)) {
        ++lineNumber;

        // Soportar saltos de línea CRLF en Windows o LF en Unix.
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }

        if (trim(line).empty()) {
            std::cerr << "Error: fila vacia en el CSV (linea " << lineNumber
                      << ").\n";
            return false;
        }

        const std::vector<std::string> rawFields = splitCsvLine(line);
        if (expectedCols == 0) {
            expectedCols = rawFields.size();
        } else if (rawFields.size() != expectedCols) {
            std::cerr << "Error: el archivo CSV no es rectangular. La linea "
                      << lineNumber << " tiene " << rawFields.size()
                      << " columnas y se esperaban " << expectedCols << ".\n";
            return false;
        }

        std::vector<double> rowValues;
        rowValues.reserve(expectedCols);

        for (size_t col = 0; col < rawFields.size(); ++col) {
            double power = 0.0;
            if (!parseFiniteDouble(rawFields[col], power)) {
                std::cerr << "Error: valor invalido o no numerico (texto/NaN/Inf) "
                          << "en la linea " << lineNumber << ", columna "
                          << (col + 1) << ": \"" << rawFields[col] << "\".\n";
                return false;
            }
            if (power < 0.0) {
                std::cerr << "Error: potencia negativa (" << power
                          << ") en la linea " << lineNumber << ", columna "
                          << (col + 1) << ". Todos los valores deben ser >= 0.\n";
                return false;
            }
            rowValues.push_back(power);
        }

        matrix.push_back(std::move(rowValues));
    }

    if (inputFile.bad()) {
        std::cerr << "Error: fallo de lectura en el archivo CSV de entrada.\n";
        return false;
    }

    if (matrix.empty()) {
        std::cerr << "Error: el archivo CSV de entrada esta vacio.\n";
        return false;
    }

    return true;
}

/**
 * Escribe una fila etiquetada con valores numéricos separados por comas.
 */
void writeCsvSeries(std::ostream& out,
                    const std::string& label,
                    const std::vector<double>& values) {
    out << label;
    for (const double value : values) {
        out << ',' << value;
    }
    out << '\n';
}

}  // namespace

int main(int argc, char* argv[]) {
    // 1. Validación exacta de los 4 argumentos requeridos.
    if (argc != 5) {
        std::cerr << "Error: cantidad de argumentos invalida.\n"
                  << "Uso: " << (argc > 0 ? argv[0] : "motor.exe")
                  << " <ruta_entrada_csv> <ruta_salida_csv> <delta_t> <tarifa>\n";
        return 1;
    }

    const std::string inputPath = argv[1];
    const std::string outputPath = argv[2];
    const std::string deltaTStr = argv[3];
    const std::string tarifaStr = argv[4];

    if (inputPath.empty() || outputPath.empty()) {
        std::cerr << "Error: las rutas de entrada y salida no pueden estar vacias.\n";
        return 1;
    }

    double deltaT = 0.0;
    if (!parseFiniteDouble(deltaTStr, deltaT) || deltaT <= 0.0) {
        std::cerr << "Error: <delta_t> debe ser un numero finito mayor que 0. "
                  << "Recibido: \"" << deltaTStr << "\".\n";
        return 1;
    }

    double tarifa = 0.0;
    if (!parseFiniteDouble(tarifaStr, tarifa) || tarifa < 0.0) {
        std::cerr << "Error: <tarifa> debe ser un numero finito mayor o igual a 0. "
                  << "Recibido: \"" << tarifaStr << "\".\n";
        return 1;
    }

    // 2. Lectura y validación de la matriz de potencias.
    std::vector<std::vector<double>> powerMatrix;
    if (!readPowerMatrix(inputPath, powerMatrix)) {
        return 1;
    }

    const size_t numIntervals = powerMatrix.size();
    const size_t numDevices = powerMatrix[0].size();

    // 3. Cálculos matemáticos.
    std::vector<double> powerPerInterval(numIntervals, 0.0);
    std::vector<double> columnSumPower(numDevices, 0.0);

    for (size_t i = 0; i < numIntervals; ++i) {
        double rowSum = 0.0;
        for (size_t j = 0; j < numDevices; ++j) {
            const double p = powerMatrix[i][j];
            rowSum += p;
            columnSumPower[j] += p;
        }
        powerPerInterval[i] = rowSum;
    }

    std::vector<double> energyPerDevice(numDevices, 0.0);
    double totalEnergy = 0.0;
    const double kwhFactor = deltaT / 1000.0;

    for (size_t j = 0; j < numDevices; ++j) {
        energyPerDevice[j] = kwhFactor * columnSumPower[j];
        totalEnergy += energyPerDevice[j];
    }

    const double totalCost = totalEnergy * tarifa;

    // 4. Escritura del archivo de salida con el formato exacto de 4 líneas.
    std::ofstream outputFile(outputPath);
    if (!outputFile.is_open()) {
        std::cerr << "Error: no se pudo crear o abrir el archivo de salida: "
                  << outputPath << '\n';
        return 1;
    }

    outputFile << std::setprecision(12);
    writeCsvSeries(outputFile, "ENERGIA_EQUIPO", energyPerDevice);
    writeCsvSeries(outputFile, "POTENCIA_INTERVALO", powerPerInterval);
    outputFile << "ENERGIA_TOTAL," << totalEnergy << '\n';
    outputFile << "COSTO_TOTAL," << totalCost << '\n';

    outputFile.flush();
    if (!outputFile.good()) {
        std::cerr << "Error: fallo al escribir los resultados en: "
                  << outputPath << '\n';
        return 1;
    }

    return 0;
}
