#include "suite.hpp"
#include "model.hpp"
#include "storage.hpp"
#include "logic.hpp"
#include "process.hpp"
#include <algorithm>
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
    try { suite.start(42, "", Suite::maxWorkers + 1); assert(false); }
    catch (const std::invalid_argument &) {}
    suite.start(42);
    suite.cancel();
    finish(suite);
    assert(!suite.complete());
    assert(suite.json().find("cancelled") != std::string::npos);
    for (auto id : {"B09","B10","L01","P03","P04","S01","S02","S03","S04","S05"}) {
        suite.start(17,id);
        finish(suite);
        if (!suite.complete()) std::cerr << suite.json();
        assert(suite.complete() && suite.snapshot().size()==1);
        assert(suite.schedule().workers == 1 && !suite.schedule().batches);
    }
    suite.start(0, "G01");
    suite.record({"G01", "pass", "quotes", "\"line\n\t\\"});
    finish(suite);
    assert(suite.complete() && suite.json().find("\\\"line\\n\\t\\\\") != std::string::npos);
    assert(suite.json(true).find("\"running\":true") != std::string::npos);
    assert(suite.json(false).find("\"running\":false") != std::string::npos);
    Trial trial;
    trial.begin(0);
    try { suite.captureGraphics(trial, "GPU", "3"); assert(false); }
    catch (const std::invalid_argument &) {}
    trial.update(1);
    trial.update(6);
    suite.captureGraphics(trial, "GPU", "3");
    assert(suite.json().find("\"intervalsMs\":[1000,5000]") != std::string::npos);
    suite.start(42, "G10");
    assert(suite.json().find("\"graphics\":") == std::string::npos);
    suite.record({"G10", "fail", "context recovery", "missing texture"});
    finish(suite);
    suite.record({"G10", "pending", "renderer", "waiting"});
    assert(suite.snapshot().front().status == "fail");
    for (unsigned jobs : {1u, 2u, Suite::maxWorkers}) {
        suite.start(42, "P08", jobs);
        finish(suite);
        const auto stats = suite.schedule();
        assert(stats.workers >= 1 && stats.workers <= std::min(stats.cpus, jobs));
        assert(stats.batches == loadBatches && stats.peak > 0 && stats.peak <= stats.workers);
        assert(suite.snapshot().front().status == "blocked" && stats.elapsedUs > 0);
        assert(stats.queueUs > 0 && stats.delivered == 1024 && stats.afterCancel == 769);
    }
    suite.start(7, "", 1);
    finish(suite);
    const auto baseline = suite.snapshot();
    assert(suite.schedule().workers == 1 && suite.schedule().peak == 1);
    suite.start(7);
    finish(suite);
    assert(!suite.complete() && suite.snapshot().size()==83);
    const auto stats = suite.schedule();
    assert(stats.workers <= std::min(stats.cpus, Suite::maxWorkers));
    assert(stats.batches == loadBatches && stats.peak <= stats.workers);
    unsigned index = 0;
    for (const auto &row : suite.snapshot()) {
        const auto &serial = baseline.at(index++);
        assert(row.id == serial.id && row.status == serial.status && row.expected == serial.expected);
        if (row.id.front() == 'L' || row.id == "G05" || row.id == "A01")
            assert(row.observed == serial.observed);
        if (row.status == "fail") std::cerr << row.id << " " << row.observed << '\n';
        assert(row.status != "fail");
    }
    std::cout << suite.json();
}
