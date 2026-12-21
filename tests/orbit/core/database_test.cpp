// A cooperating writer for a separate process to observe and interrupt.
// Only create new files in a fresh directory, even if launched by accident.
#include "database.hpp"
#include <sqlite3.h>
#include <fstream>
#include <iostream>
#include <memory>

int main(int argc, char **argv) {
    if (argc != 2 || std::string(argv[1]) != "--hold") return 2;
    try {
        const auto dir = std::filesystem::path("orbit-writer");
        if (!std::filesystem::create_directory(dir)) return 2;
        std::cout << orbit::databaseTrial(dir, {1, 0, 7}, {2, 0, 255, 7}) << std::endl;
        sqlite3 *raw = nullptr;
        const int rc = sqlite3_open_v2("orbit-writer/media.db", &raw, SQLITE_OPEN_READWRITE, nullptr);
        std::unique_ptr<sqlite3, decltype(&sqlite3_close)> db(raw, sqlite3_close);
        if (rc != SQLITE_OK ||
            sqlite3_exec(raw, "PRAGMA synchronous=FULL; BEGIN IMMEDIATE;"
                              "UPDATE media SET payload=zeroblob(131072) WHERE id=1",
                         nullptr, nullptr, nullptr) != SQLITE_OK ||
            sqlite3_changes(raw) != 1 || sqlite3_db_cacheflush(raw) != SQLITE_OK) return 1;
        if (!std::ofstream(dir / "ready").put('1')) return 1;
        std::cin.get(); // EOF allows an orderly rollback if the observer stops early.
        return sqlite3_exec(raw, "ROLLBACK", nullptr, nullptr, nullptr) == SQLITE_OK ? 0 : 1;
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
