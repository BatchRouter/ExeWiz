#include "graphics.hpp"
#include <fstream>
#include <iomanip>
#include <locale>

namespace {
// GL strings are supplied by the driver. Escape control bytes as well as quotes.
void stringValue(std::ostream &out, const std::string &text) {
    out << '"';
    for (unsigned char c : text) {
        if (c < 32 || c >= 127) {
            out << "\\u00" << std::hex << std::setw(2) << std::setfill('0') << unsigned(c) << std::dec;
        } else {
            if (c == '"' || c == '\\') out << '\\';
            out << c;
        }
    }
    out << '"';
}
}

void writeReport(const std::filesystem::path &path, const Result &result) {
    const auto &t = result.trial;
    std::ofstream out;
    out.exceptions(std::ios::badbit | std::ios::failbit);
    out.open(path, std::ios::binary);
    out.imbue(std::locale::classic());
    out << std::boolalpha << std::setprecision(12);
    out << "{\n  \"status\":\"" << (t.done && t.passed == 4 ? "PASS" : "FAIL")
        << "\",\n  \"execution\":\"native\",\n  \"language\":\"C++\",\n  \"renderer\":";
    stringValue(out, result.renderer);
    out << ",\n  \"glVersion\":";
    stringValue(out, result.glVersion);
    out << ",\n  \"software\":" << result.software
        << ",\n  \"setupMs\":" << result.setupMs << ',';
    t.writeMeasurements(out);
    out << "\n}\n";
    out.close();
}

void saveJson(const std::filesystem::path &path, const std::string &json) {
    std::ofstream out;
    out.exceptions(std::ios::badbit | std::ios::failbit);
    out.open(path, std::ios::binary);
    out << json << '\n';
    out.close();
}
