import Foundation

struct Report: Encodable {
    let renderer: String
    let execution: String
    let checks: [String: Bool]
    let passed: Int
    let failed: Int
    let untested: Int
    let fps: Double
    let medianMs: Double
    let p95Ms: Double
    let seconds: Double
    let intervalsMs: [Double]

    static var url: URL {
        URL.documentsDirectory.appendingPathComponent("orbit-results.json")
    }

    var summary: String {
        "\(passed) passed   \(failed) failed   \(untested) untested"
    }
}

final class RunChecks {
    private let start: Double
    private var previous: Double?
    private var intervals: [Double] = []
    private var samples: [PixelSample] = []

    init(start: Double) { self.start = start }

    func wantsSample(at time: Double) -> Bool {
        samples.isEmpty || (samples.count == 1 && time - start >= 1.35)
    }

    private func testCounter() -> Bool {
        guard var tally = try? Tally(setting: "7\r\n") else { return false }
        tally.undo()
        guard tally.count == 0 else { return false }
        for _ in 0..<10 { tally.add() }
        guard tally.count == 7 else { return false }
        tally.undo()
        guard tally.count == 6 else { return false }
        tally.reset()
        return tally.count == 0
    }

    private func changed(_ lhs: [UInt32], _ rhs: [UInt32]) -> Bool {
        lhs.count == rhs.count && Set(lhs).count > 5 && Set(rhs).count > 5 && lhs != rhs
    }

    func record(time: Double, sample: PixelSample?, renderer: String) -> Report? {
        if let sample { samples.append(sample) }
        if let previous { intervals.append((time - previous) * 1000) }
        previous = time
        let elapsed = time - start
        guard elapsed >= 6, !intervals.isEmpty else { return nil }

        let sorted = intervals.sorted()
        let invalid = ["", "0", "1000", "-1", "7x", "7\n\n"].allSatisfy {
            (try? Tally(setting: $0)) == nil
        }
        let checks = [
            "counter": testCounter(),
            "settings": invalid && (try? Orbit.asset("missing", "txt")) == nil,
            "motion": Orbit(seconds: 3).morph == 1 && Orbit(seconds: 86400).angle == 0
                && Orbit(seconds: 2).image.x == 1 && Orbit(seconds: 1.5).image.y == 1,
            "shape": samples.count == 2 && changed(samples[0].shape, samples[1].shape),
            "image": samples.count == 2 && changed(samples[0].image, samples[1].image)
        ]
        let passed = checks.values.filter { $0 }.count
        #if targetEnvironment(simulator)
        let execution = "iOS Simulator"
        #else
        let execution = "iOS device"
        #endif
        return Report(renderer: renderer, execution: execution, checks: checks,
                      passed: passed, failed: checks.count - passed, untested: 0,
                      fps: Double(sorted.count) / elapsed, medianMs: sorted[(sorted.count - 1) / 2],
                      p95Ms: sorted[Int(ceil(Double(sorted.count) * 0.95)) - 1],
                      seconds: elapsed, intervalsMs: intervals)
    }
}
