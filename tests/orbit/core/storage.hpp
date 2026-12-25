#pragma once
#include "check.hpp"
#include <filesystem>
#include <functional>

namespace orbit {
int transformFile(const std::filesystem::path &input, const std::filesystem::path &output);

// Supply an existing private directory for one account and application. Use one
// writer at a time. Errors throw. No default profile or global path is used.
// Reserve tally.pending for incomplete writes. A restart discards a recognized
// prefix under the same writer lock. No uncommitted record is promoted.
// V1 is {1, count_hi, count_lo}. V2 appends a big-endian CRC32 to {2, hi, lo}.
// Loading v1 migrates it once. Restore explicitly reinstates the previous file,
// including its original version. A directory sync error can occur after
// replacement. Reopen to check the visible count before retrying. Storage
// hardware and filesystem behavior determine power-loss durability.
void saveTally(const std::filesystem::path &directory, int count);
int loadTally(const std::filesystem::path &directory);
int restoreTally(const std::filesystem::path &directory);

// Platforms without a process launcher still run the filesystem probes.
using LockTrial = std::function<void(const std::filesystem::path &)>;
Check checkStorage(std::string_view id, std::uint32_t seed, const LockTrial &locks = {});
}
