#include "suite.hpp"
#include "storage.hpp"
#include "logic.hpp"
#include "process.hpp"
#include <cassert>
#include <chrono>
#include <iostream>

using namespace orbit;

static void finish(Suite &suite) {
    auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(30);
    while (suite.running()) {
        assert(std::chrono::steady_clock::now() < deadline);
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
}

int main() {
    Suite suite;
    assert(suite.snapshot().size() == 83 && !suite.complete());
    assert(title("S05") == "Truncated input" && title("BAD").empty());
    try { suite.start(1,"unknown"); assert(false); }
    catch (const std::invalid_argument &) {}
    suite.start(42);
    suite.cancel();
    finish(suite);
    assert(!suite.complete());
    assert(suite.json().find("cancelled") != std::string::npos);
    for (auto id : {"L01","P03","P04","S01","S02","S03","S04","S05"}) {
        suite.start(17,id);
        finish(suite);
        if (!suite.complete()) std::cerr << suite.json();
        assert(suite.complete() && suite.snapshot().size()==1);
    }
    suite.start(0, "G01");
    suite.record({"G01", "pass", "quotes", "\"line\n\t\\"});
    finish(suite);
    assert(suite.complete() && suite.json().find("\\\"line\\n\\t\\\\") != std::string::npos);
    assert(suite.json(true).find("\"running\":true") != std::string::npos);
    assert(suite.json(false).find("\"running\":false") != std::string::npos);
    suite.start(42, "G10");
    suite.record({"G10", "fail", "context recovery", "missing texture"});
    finish(suite);
    suite.record({"G10", "pending", "renderer", "waiting"});
    assert(suite.snapshot().front().status == "fail");
    suite.start(7);
    finish(suite);
    assert(!suite.complete() && suite.snapshot().size()==83);
    for (const auto &row : suite.snapshot()) {
        if (row.status == "fail") std::cerr << row.id << " " << row.observed << '\n';
        assert(row.status != "fail");
    }
    std::cout << suite.json();
}
