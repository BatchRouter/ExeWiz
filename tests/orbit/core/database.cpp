#include "database.hpp"
#include <sqlite3.h>
#include <algorithm>
#include <array>
#include <memory>
#include <stdexcept>
#include <string_view>

namespace orbit {
namespace {
using Bytes = std::vector<std::uint8_t>;
using Database = std::unique_ptr<sqlite3, decltype(&sqlite3_close)>;
using Statement = std::unique_ptr<sqlite3_stmt, decltype(&sqlite3_finalize)>;

void expect(bool ok, const char *what) {
    if (!ok) throw std::runtime_error(what);
}

Database connect(const std::filesystem::path &path, bool create = false) {
    sqlite3 *raw = nullptr;
    const int flags = SQLITE_OPEN_READWRITE | SQLITE_OPEN_PRIVATECACHE | (create ? SQLITE_OPEN_CREATE : 0);
    const int rc = sqlite3_open_v2(path.u8string().c_str(), &raw, flags, nullptr);
    Database db(raw, sqlite3_close);
    expect(rc == SQLITE_OK, "SQLite open failed");
    return db;
}

void execute(const Database &db, const char *sql, int expected = SQLITE_OK) {
    const int rc = sqlite3_exec(db.get(), sql, nullptr, nullptr, nullptr);
    if (rc != expected)
        throw std::runtime_error(std::string("SQLite ") + sql + " expected " +
                                 std::to_string(expected) + ", got " + std::to_string(rc));
}

Statement prepare(const Database &db, const char *sql) {
    sqlite3_stmt *raw = nullptr;
    const auto rc = sqlite3_prepare_v2(db.get(), sql, -1, &raw, nullptr);
    Statement stmt(raw, sqlite3_finalize);
    expect(rc == SQLITE_OK, "SQLite statement preparation failed");
    return stmt;
}

void scalar(const Database &db, const char *sql, int expected) {
    auto stmt = prepare(db, sql);
    expect(sqlite3_step(stmt.get()) == SQLITE_ROW && sqlite3_column_type(stmt.get(), 0) == SQLITE_INTEGER &&
           sqlite3_column_int(stmt.get(), 0) == expected && sqlite3_step(stmt.get()) == SQLITE_DONE,
           "SQLite schema or row count differs");
}

void store(const Database &db, const char *sql, const Bytes &data) {
    auto stmt = prepare(db, sql);
    expect(sqlite3_bind_blob64(stmt.get(), 1, data.data(), data.size(), SQLITE_TRANSIENT) == SQLITE_OK &&
           sqlite3_step(stmt.get()) == SQLITE_DONE && sqlite3_changes(db.get()) == 1,
           "SQLite payload write failed");
}

void verify(const Database &db, int version, const Bytes &payload) {
    scalar(db, "PRAGMA user_version", version);
    scalar(db, "SELECT count(*) FROM media", 1);
    scalar(db, "SELECT count(*) FROM pragma_table_info('media') WHERE name='codec'", version - 1);
    if (version == 2) scalar(db, "SELECT codec FROM media WHERE id=1", 2);

    sqlite3_blob *raw = nullptr;
    const int rc = sqlite3_blob_open(db.get(), "main", "media", "payload", 1, 0, &raw);
    std::unique_ptr<sqlite3_blob, decltype(&sqlite3_blob_close)> blob(raw, sqlite3_blob_close);
    expect(rc == SQLITE_OK && sqlite3_blob_bytes(raw) == int(payload.size()), "SQLite BLOB length differs");
    std::array<std::uint8_t, 17> chunk{};
    for (std::size_t offset = 0; offset < payload.size(); offset += chunk.size()) {
        const auto size = std::min(chunk.size(), payload.size() - offset);
        expect(sqlite3_blob_read(raw, chunk.data(), int(size), int(offset)) == SQLITE_OK &&
               std::equal(chunk.begin(), chunk.begin() + size, payload.begin() + offset),
               "SQLite partial read differs");
    }
    expect(sqlite3_blob_read(raw, chunk.data(), 1, int(payload.size())) == SQLITE_ERROR,
           "SQLite accepted a read past the end");
}

void migrate(const Database &db, const Bytes &data) {
    execute(db, "BEGIN IMMEDIATE");
    execute(db, "ALTER TABLE media ADD COLUMN codec INTEGER NOT NULL DEFAULT 1");
    store(db, "UPDATE media SET codec=2,payload=? WHERE id=1", data);
    execute(db, "PRAGMA user_version=2");
}
}

std::string databaseTrial(const std::filesystem::path &directory, const Bytes &original, const Bytes &compressed) {
    const auto path = directory / "media.db";
    expect(!std::filesystem::exists(path), "Refuse to replace an existing database");
    {
        auto writer = connect(path, true);
        execute(writer, "CREATE TABLE media(id INTEGER PRIMARY KEY, payload BLOB NOT NULL)");
        store(writer, "INSERT INTO media VALUES(1,?)", original);
        execute(writer, "PRAGMA user_version=1");
        auto peer = connect(path);
        migrate(writer, compressed);
        verify(writer, 2, compressed);
        verify(peer, 1, original);
        execute(peer, "BEGIN IMMEDIATE", SQLITE_BUSY);
        execute(writer, "ROLLBACK");
        verify(writer, 1, original);
        migrate(peer, compressed);
        verify(writer, 1, original);
        execute(peer, "COMMIT");
        verify(writer, 2, compressed);
    }
    auto reopened = connect(path);
    verify(reopened, 2, compressed);
    auto check = prepare(reopened, "PRAGMA integrity_check");
    expect(sqlite3_step(check.get()) == SQLITE_ROW &&
           sqlite3_column_type(check.get(), 0) == SQLITE_TEXT &&
           std::string_view(reinterpret_cast<const char *>(sqlite3_column_text(check.get(), 0))) == "ok" &&
           sqlite3_step(check.get()) == SQLITE_DONE, "SQLite integrity check failed");
    return std::string("SQLite ") + sqlite3_libversion() +
        " v1 to v2, busy writer, isolated reads, rollback, commit, reopen, integrity and 17-byte reads verified";
}
}
